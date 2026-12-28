"""Uso:
    python -m conciliacion --empresa 1 --cuenta 1 --formato banco_prueba_a \
        --extracto data/ejemplos/extractos/banco_a_distribuidora_2026-11_2026-12.csv

Solo lee la base: no modifica pagos ni movimientos. El Excel es una propuesta:
una persona marca Sí en la columna ¿Aprobar? de la hoja Conciliados y después
se registra con python -m conciliacion.registrar.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from .base_datos import crear_motor, obtener_cuenta, obtener_pagos
from .configuracion import ErrorConfiguracion, cargar_formato
from .excel import escribir_excel
from .extracto import leer_extracto
from .motor import conciliar
from .planilla import huella, tiene_aprobaciones


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="conciliacion", description="Concilia un extracto bancario contra los pagos.")
    parser.add_argument("--empresa", type=int, required=True, help="id de la empresa")
    parser.add_argument("--cuenta", type=int, required=True, help="id de la cuenta bancaria de esa empresa")
    parser.add_argument("--formato", required=True, help="nombre del YAML en config/bancos, sin extensión")
    parser.add_argument("--extracto", type=Path, required=True, help="archivo exportado del homebanking")
    parser.add_argument("--desde", type=date.fromisoformat, help="inicio del período (AAAA-MM-DD). Default: primer movimiento")
    parser.add_argument("--hasta", type=date.fromisoformat, help="fin del período (AAAA-MM-DD). Default: último movimiento")
    parser.add_argument("--salida", type=Path, default=Path("data/salida"), help="carpeta del Excel (default: data/salida)")
    args = parser.parse_args(argv)

    try:
        formato = cargar_formato(args.formato)
        movimientos = leer_extracto(args.extracto, formato)
        if movimientos.empty:
            print("El extracto no tiene movimientos.", file=sys.stderr)
            return 1
        # El período lo define el extracto, no el último movimiento: un pago hecho después
        # del último débito pero dentro del período también tiene que aparecer en el banco.
        desde = args.desde or movimientos["fecha"].min()
        hasta = args.hasta or movimientos["fecha"].max()
        if desde > hasta:
            raise ValueError("--desde es posterior a --hasta")

        motor = crear_motor()
        cuenta = obtener_cuenta(motor, args.empresa, args.cuenta)
        # Se traen pagos desde unos días antes: el banco puede registrar el débito más tarde.
        pagos = obtener_pagos(motor, args.empresa, args.cuenta, desde - timedelta(days=formato.tolerancia_dias), hasta)
    except (ErrorConfiguracion, FileNotFoundError, LookupError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    resultado = conciliar(movimientos, pagos, formato.tolerancia_dias, formato.reglas)

    nombre = f"conciliacion_e{args.empresa}_c{args.cuenta}_{desde:%Y-%m-%d}_{hasta:%Y-%m-%d}.xlsx"
    encabezado = {
        "Empresa": f"{cuenta['razon_social']} (CUIT {cuenta['cuit']})",
        "Banco": f"{cuenta['banco']} - formato {formato.nombre}",
        "CBU": cuenta["cbu"] or "",
        "Período": f"{desde:%d/%m/%Y} al {hasta:%d/%m/%Y}",
        "Extracto": args.extracto.name,
    }
    control = {
        "empresa_id": args.empresa,
        "cuenta_id": args.cuenta,
        "formato": args.formato,
        "extracto": str(args.extracto.resolve()),
        "sha256": huella(args.extracto),
    }
    try:
        destino = args.salida / nombre
        if destino.exists() and tiene_aprobaciones(destino):
            print(f"Error: {destino} ya tiene aprobaciones marcadas. Movelo o usá otra carpeta con --salida.", file=sys.stderr)
            return 1
        ruta = escribir_excel(resultado, destino, encabezado, control)
    except PermissionError:
        print(f"Error: no se pudo escribir {args.salida / nombre}. ¿Está abierto en Excel?", file=sys.stderr)
        return 1

    resumen = resultado.resumen()
    print(f"{cuenta['razon_social']} | {cuenta['banco']} | {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}")
    for registro in resumen.itertuples(index=False):
        print(f"  {registro.concepto:<58} {registro.cantidad:>4}")
    print(f"  Resueltos sin intervención: {resumen.attrs['porcentaje_automatico']:.0%}")
    print(f"Excel: {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
