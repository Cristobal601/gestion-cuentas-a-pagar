"""Acceso a PostgreSQL. Todas las consultas filtran por empresa_id."""
from __future__ import annotations

import os
from datetime import date

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import Connection, Engine, create_engine, text


def crear_motor(variable: str = "DATABASE_URL") -> Engine:
    load_dotenv()
    url = os.environ.get(variable)
    if not url:
        raise RuntimeError(f"Falta {variable} en .env. Mirá .env.example.")
    # SQLAlchemy necesita saber qué driver usar: psycopg 3.
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return create_engine(url)


def obtener_cuenta(motor: Engine, empresa_id: int, cuenta_id: int) -> dict:
    """Datos de la cuenta. Falla si la cuenta no es de esa empresa."""
    consulta = text(
        """
        SELECT e.razon_social, e.cuit, c.banco, c.cbu, c.alias, c.moneda
        FROM cxp.cuenta_bancaria c
        JOIN cxp.empresa e ON e.id = c.empresa_id
        WHERE c.empresa_id = :empresa_id AND c.id = :cuenta_id
        """
    )
    with motor.connect() as conexion:
        fila = conexion.execute(consulta, {"empresa_id": empresa_id, "cuenta_id": cuenta_id}).mappings().first()
    if fila is None:
        raise LookupError(f"La empresa {empresa_id} no tiene una cuenta bancaria con id {cuenta_id}")
    return dict(fila)


def obtener_pagos(motor: Engine, empresa_id: int, cuenta_id: int, desde: date, hasta: date) -> pd.DataFrame:
    """Pagos de la cuenta en el período, con los CUIT y nombres de los proveedores que cancelan.

    Un pago puede cancelar facturas de varios proveedores (pago_aplicacion), por eso
    los CUIT se juntan en un texto separado por comas.
    """
    consulta = text(
        """
        SELECT p.id                                   AS pago_id,
               p.fecha,
               (p.importe * 100)::bigint              AS centavos,
               p.medio,
               coalesce(p.referencia, '')             AS referencia,
               coalesce(string_agg(DISTINCT pr.cuit, ','), '')          AS cuits,
               coalesce(string_agg(DISTINCT pr.razon_social, ', '), '') AS proveedores
        FROM cxp.pago p
        LEFT JOIN cxp.pago_aplicacion pa ON pa.empresa_id = p.empresa_id AND pa.pago_id = p.id
        LEFT JOIN cxp.factura f          ON f.empresa_id = pa.empresa_id AND f.id = pa.factura_id
        LEFT JOIN cxp.proveedor pr       ON pr.empresa_id = f.empresa_id AND pr.id = f.proveedor_id
        WHERE p.empresa_id = :empresa_id
          AND p.cuenta_bancaria_id = :cuenta_id
          AND p.fecha BETWEEN :desde AND :hasta
        GROUP BY p.id
        ORDER BY p.fecha, p.id
        """
    )
    parametros = {"empresa_id": empresa_id, "cuenta_id": cuenta_id, "desde": desde, "hasta": hasta}
    with motor.connect() as conexion:
        pagos = pd.read_sql(consulta, conexion, params=parametros)
    pagos["importe"] = pagos["centavos"] / 100
    return pagos


def obtener_importes(conexion: Connection, empresa_id: int, cuenta_id: int, pagos: list[int]) -> dict[int, int]:
    """Importe en centavos de cada pago pedido, si es de esa empresa y esa cuenta."""
    consulta = text(
        """
        SELECT id, (importe * 100)::bigint AS centavos
        FROM cxp.pago
        WHERE empresa_id = :empresa_id AND cuenta_bancaria_id = :cuenta_id AND id = ANY(:pagos)
        """
    )
    filas = conexion.execute(consulta, {"empresa_id": empresa_id, "cuenta_id": cuenta_id, "pagos": pagos})
    return {fila.id: fila.centavos for fila in filas}


def registrar_movimiento(conexion: Connection, empresa_id: int, cuenta_id: int, par: dict) -> str:
    """Vincula un movimiento del banco con su pago. Devuelve qué hizo.

    Si el movimiento ya estaba importado sin conciliar, completa pago_id; si no, lo inserta.
    """
    datos = {
        "empresa_id": empresa_id,
        "cuenta_id": cuenta_id,
        "pago_id": par["pago_id"],
        "fecha": par["fecha"],
        "descripcion": par["descripcion"],
        "referencia": par["referencia"] or None,
        "centavos": par["centavos"],
    }
    mismo_movimiento = """
        cuenta_bancaria_id = :cuenta_id AND fecha = :fecha AND descripcion = :descripcion
        AND importe = CAST(:centavos AS numeric) / 100
        AND (referencia IS NULL OR referencia = :referencia)
    """
    previo = conexion.execute(
        text(
            f"""
            SELECT ({mismo_movimiento}) IS TRUE AS coincide
            FROM cxp.movimiento_bancario
            WHERE empresa_id = :empresa_id AND pago_id = :pago_id
            """
        ),
        datos,
    ).first()
    if previo is not None:
        if previo.coincide:
            return "ya estaba registrado"
        raise ValueError(f"el pago {par['pago_id']} ya está conciliado con otro movimiento")

    actualizado = conexion.execute(
        text(
            f"""
            UPDATE cxp.movimiento_bancario SET pago_id = :pago_id
            WHERE empresa_id = :empresa_id AND pago_id IS NULL AND id = (
                SELECT id FROM cxp.movimiento_bancario
                WHERE empresa_id = :empresa_id AND pago_id IS NULL AND {mismo_movimiento}
                ORDER BY referencia NULLS LAST, id
                LIMIT 1
                FOR UPDATE
            )
            """
        ),
        datos,
    )
    if actualizado.rowcount:
        return "conciliado (el movimiento ya estaba importado)"

    # Si ese movimiento del banco ya está vinculado a otro pago, no se inserta de nuevo.
    # Solo se puede asegurar cuando el banco informa número de comprobante.
    ocupado = conexion.execute(
        text(
            """
            SELECT pago_id FROM cxp.movimiento_bancario
            WHERE empresa_id = :empresa_id AND cuenta_bancaria_id = :cuenta_id AND fecha = :fecha
              AND descripcion = :descripcion AND importe = CAST(:centavos AS numeric) / 100
              AND referencia = :referencia
            """
        ),
        datos,
    ).first()
    if ocupado is not None:
        raise ValueError(f"el movimiento de la fila {par['fila']} ya está conciliado con el pago {ocupado.pago_id}")

    conexion.execute(
        text(
            """
            INSERT INTO cxp.movimiento_bancario
                (empresa_id, cuenta_bancaria_id, fecha, descripcion, importe, referencia, pago_id)
            VALUES (:empresa_id, :cuenta_id, :fecha, :descripcion, CAST(:centavos AS numeric) / 100, :referencia, :pago_id)
            """
        ),
        datos,
    )
    return "conciliado (movimiento nuevo)"
