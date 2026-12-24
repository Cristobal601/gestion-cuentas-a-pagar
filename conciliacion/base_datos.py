"""Acceso a PostgreSQL. Todas las consultas filtran por empresa_id."""
from __future__ import annotations

import os
from datetime import date

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, text


def crear_motor() -> Engine:
    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Falta DATABASE_URL. Copiá .env.example a .env y completalo.")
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
