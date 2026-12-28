"""Proveedores a validar. Todas las consultas filtran por empresa_id."""
from __future__ import annotations

from sqlalchemy import Connection, Engine, text


def obtener_proveedores(motor: Engine, empresa_id: int) -> tuple[str, list[dict]]:
    """Razón social de la empresa y sus proveedores."""
    with motor.connect() as conexion:
        empresa = conexion.execute(
            text("SELECT razon_social FROM cxp.empresa WHERE id = :empresa_id"), {"empresa_id": empresa_id}
        ).scalar()
        if empresa is None:
            raise LookupError(f"No existe la empresa {empresa_id}")
        filas = conexion.execute(
            text(
                """
                SELECT id, cuit, razon_social, estado_arca
                FROM cxp.proveedor
                WHERE empresa_id = :empresa_id
                ORDER BY razon_social, id
                """
            ),
            {"empresa_id": empresa_id},
        ).mappings()
        return empresa, [dict(fila) for fila in filas]


def guardar_estado(conexion: Connection, empresa_id: int, proveedor_id: int, cuit: str, estado: str) -> None:
    """Guarda el estado y la fecha. Exige el mismo CUIT que se consultó, por si lo cambiaron mientras tanto."""
    resultado = conexion.execute(
        text(
            """
            UPDATE cxp.proveedor SET estado_arca = :estado, verificado_en = now()
            WHERE empresa_id = :empresa_id AND id = :proveedor_id AND cuit = :cuit
            """
        ),
        {"empresa_id": empresa_id, "proveedor_id": proveedor_id, "cuit": cuit, "estado": estado},
    )
    if resultado.rowcount != 1:
        raise LookupError(f"El proveedor {proveedor_id} cambió mientras se validaba: volvé a correr el comando")
