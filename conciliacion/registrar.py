"""Registra en la base los emparejamientos aprobados en el Excel.

Uso:
    python -m conciliacion.registrar data/salida/conciliacion_e1_c1_2026-11-04_2026-12-15.xlsx

Registra solo las filas de la hoja Conciliados marcadas con Sí. Es todo o nada:
ante cualquier problema no se guarda ninguna. Se puede repetir sin duplicar.
Usa DATABASE_URL_REGISTRO, un usuario distinto del que arma la propuesta.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from zipfile import BadZipFile

from sqlalchemy.exc import SQLAlchemyError

from .base_datos import crear_motor, obtener_cuenta, obtener_importes, registrar_movimiento
from .configuracion import ErrorConfiguracion, cargar_formato
from .extracto import leer_extracto
from .planilla import ErrorPlanilla, huella, leer_planilla, verificar


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="conciliacion.registrar", description="Registra los emparejamientos aprobados en el Excel."
    )
    parser.add_argument("planilla", type=Path, help="Excel revisado, con la columna ¿Aprobar? completa")
    parser.add_argument("--extracto", type=Path, help="extracto original, si se movió de lugar")
    args = parser.parse_args(argv)

    try:
        control, aprobados = leer_planilla(args.planilla)
        if not aprobados:
            print("No hay filas marcadas con Sí: no se registró nada.")
            return 0

        empresa_id, cuenta_id = int(control["empresa_id"]), int(control["cuenta_id"])
        extracto = args.extracto or Path(control["extracto"])
        if not extracto.exists():
            raise FileNotFoundError(f"No existe el extracto {extracto}. Indicá dónde está con --extracto")
        if huella(extracto) != control["sha256"]:
            raise ErrorPlanilla("el extracto cambió desde que se generó la planilla: generala de nuevo")
        movimientos = leer_extracto(extracto, cargar_formato(control["formato"]))

        motor = crear_motor("DATABASE_URL_REGISTRO")
        cuenta = obtener_cuenta(motor, empresa_id, cuenta_id)
        resultados = []
        with motor.begin() as conexion:  # una sola transacción: si algo falla, se deshace todo
            pagos = obtener_importes(conexion, empresa_id, cuenta_id, [a.pago_id for a in aprobados])
            for par in verificar(aprobados, movimientos, pagos):
                resultados.append((par, registrar_movimiento(conexion, empresa_id, cuenta_id, par)))
    except SQLAlchemyError as error:
        print(f"Error de base de datos, no se registró nada: {getattr(error, 'orig', None) or error}", file=sys.stderr)
        return 1
    except BadZipFile:
        print(f"Error: {args.planilla} no es un Excel válido.", file=sys.stderr)
        return 1
    except PermissionError as error:
        print(f"Error: no se pudo leer {error.filename}. ¿Está abierto en Excel?", file=sys.stderr)
        return 1
    except (ErrorConfiguracion, OSError, LookupError, RuntimeError, ValueError) as error:
        print(f"Error, no se registró nada: {error}", file=sys.stderr)
        return 1

    print(f"{cuenta['razon_social']} | {cuenta['banco']}")
    for par, estado in resultados:
        importe = f"{-par['importe']:,.2f}".translate(str.maketrans(",.", ".,"))
        print(f"  {par['fecha']:%d/%m/%Y}  {importe:>15}  pago {par['pago_id']:<6} {estado}")
    nuevos = sum(estado != "ya estaba registrado" for _, estado in resultados)
    print(f"Registrados: {nuevos}. Ya estaban: {len(resultados) - nuevos}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
