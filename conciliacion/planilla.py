"""Lee del Excel revisado qué emparejamientos aprobó la persona.

Del Excel solo se toma la decisión (qué fila del extracto con qué pago). Los datos
que se registran salen del extracto original y de la base: si alguien modifica un
importe en la planilla, se detecta y no se registra nada.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from .excel import COLUMNAS, HOJA_CONCILIADOS, HOJA_CONTROL

CLAVES_CONTROL = ("empresa_id", "cuenta_id", "formato", "extracto", "sha256")


class ErrorPlanilla(ValueError):
    """La planilla no se puede registrar tal como está."""


@dataclass(frozen=True)
class Aprobado:
    fila: int
    pago_id: int
    fecha: object
    centavos: int


def huella(ruta: Path) -> str:
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def tiene_aprobaciones(ruta: Path) -> bool:
    """True si alguien ya completó la columna de aprobación."""
    libro = load_workbook(ruta, data_only=True)
    try:
        if HOJA_CONCILIADOS not in libro.sheetnames:
            return False
        filas = list(libro[HOJA_CONCILIADOS].iter_rows(values_only=True))
    finally:
        libro.close()
    titulo = COLUMNAS["aprobar"][0]
    if not filas or titulo not in filas[0]:
        return False
    columna = filas[0].index(titulo)
    return any(str(fila[columna] or "").strip() for fila in filas[1:])


def leer_planilla(ruta: Path) -> tuple[dict, list[Aprobado]]:
    """Devuelve los datos de control y los emparejamientos marcados con Sí."""
    libro = load_workbook(ruta, data_only=True)
    try:
        if HOJA_CONTROL not in libro.sheetnames or HOJA_CONCILIADOS not in libro.sheetnames:
            raise ErrorPlanilla("El archivo no es una planilla de conciliación con aprobación: generala de nuevo")
        control = {f[0]: f[1] for f in libro[HOJA_CONTROL].iter_rows(max_col=2, values_only=True)}
        filas = list(libro[HOJA_CONCILIADOS].iter_rows(values_only=True))
    finally:
        libro.close()

    if any(control.get(clave) in (None, "") for clave in CLAVES_CONTROL):
        raise ErrorPlanilla(f"La hoja {HOJA_CONTROL} está incompleta: generá la planilla de nuevo")

    titulos = list(filas[0]) if filas else []
    indices = {}
    for nombre in ("aprobar", "fila_extracto", "pago_id", "fecha_movimiento", "importe_movimiento"):
        titulo = COLUMNAS[nombre][0]
        if titulo not in titulos:
            raise ErrorPlanilla(f"Falta la columna '{titulo}' en la hoja {HOJA_CONCILIADOS}")
        indices[nombre] = titulos.index(titulo)

    aprobados = []
    for numero, fila in enumerate(filas[1:], start=2):
        marca = str(fila[indices["aprobar"]] or "").strip().casefold()
        if marca in ("", "no"):
            continue
        if marca not in ("sí", "si"):
            raise ErrorPlanilla(f"{HOJA_CONCILIADOS}, fila {numero}: en '¿Aprobar?' va Sí o No, no {marca!r}")
        try:
            fecha = fila[indices["fecha_movimiento"]]
            aprobados.append(
                Aprobado(
                    fila=int(fila[indices["fila_extracto"]]),
                    pago_id=int(fila[indices["pago_id"]]),
                    fecha=fecha.date() if isinstance(fecha, datetime) else fecha,
                    centavos=-round(float(fila[indices["importe_movimiento"]]) * 100),
                )
            )
        except (TypeError, ValueError):
            raise ErrorPlanilla(f"{HOJA_CONCILIADOS}, fila {numero}: hay datos vacíos o inválidos") from None
    return control, aprobados


def verificar(aprobados: list[Aprobado], movimientos: pd.DataFrame, pagos: dict[int, int]) -> list[dict]:
    """Contrasta lo aprobado con el extracto y con los pagos de la base ({pago_id: centavos}).

    Junta todos los problemas en un solo error. Si no hay, devuelve lo que hay que registrar.
    """
    por_fila = {m["fila"]: m for m in movimientos.to_dict("records")}
    errores, pares = [], []
    filas_vistas, pagos_vistos = set(), set()
    for a in aprobados:
        lugar = f"Fila {a.fila} del extracto con pago {a.pago_id}"
        if a.fila in filas_vistas or a.pago_id in pagos_vistos:
            errores.append(f"{lugar}: el movimiento o el pago está aprobado dos veces")
        filas_vistas.add(a.fila)
        pagos_vistos.add(a.pago_id)

        m = por_fila.get(a.fila)
        if m is None:
            errores.append(f"{lugar}: esa fila no existe en el extracto")
        elif (m["fecha"], m["centavos"]) != (a.fecha, a.centavos):
            errores.append(f"{lugar}: la fecha o el importe de la planilla no coincide con el extracto")
        elif a.pago_id not in pagos:
            errores.append(f"{lugar}: el pago no existe en esa cuenta")
        elif pagos[a.pago_id] != -m["centavos"]:
            errores.append(f"{lugar}: el importe del pago en la base no coincide con el del banco")
        else:
            pares.append({**m, "pago_id": a.pago_id})
    if errores:
        raise ErrorPlanilla("\n  ".join(["la planilla tiene problemas:", *errores]))
    return pares
