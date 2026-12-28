"""Escribe el resultado de la conciliación en un Excel listo para revisar."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from .motor import Resultado

FORMATO_PESOS = '#,##0.00;[Red]-#,##0.00'
FORMATO_FECHA = "DD/MM/YYYY"
RELLENO_ENCABEZADO = PatternFill("solid", fgColor="1F4E78")
RELLENO_ALERTA = PatternFill("solid", fgColor="FCE4D6")
RELLENO_COMPLETAR = PatternFill("solid", fgColor="FFF2CC")

HOJA_CONCILIADOS = "Conciliados"
HOJA_CONTROL = "Control"  # oculta: la usa el comando que registra

# Nombre interno -> (encabezado en el Excel, ancho, formato)
COLUMNAS = {
    "aprobar": ("¿Aprobar?", 12, None),
    "fila_extracto": ("Fila extracto", 12, None),
    "fila": ("Fila extracto", 12, None),
    "fecha_movimiento": ("Fecha banco", 12, FORMATO_FECHA),
    "fecha_pago": ("Fecha pago", 12, FORMATO_FECHA),
    "fecha": ("Fecha", 12, FORMATO_FECHA),
    "descripcion": ("Descripción del banco", 38, None),
    "importe_movimiento": ("Importe banco", 15, FORMATO_PESOS),
    "importe_pago": ("Importe pago", 15, FORMATO_PESOS),
    "importe": ("Importe", 15, FORMATO_PESOS),
    "diferencia": ("Diferencia", 13, FORMATO_PESOS),
    "pago_id": ("Pago", 8, None),
    "referencia_pago": ("Referencia", 12, None),
    "referencia": ("Referencia", 14, None),
    "proveedores": ("Proveedores", 34, None),
    "medio": ("Medio", 14, None),
    "dias": ("Días", 7, None),
    "regla": ("Regla", 22, None),
    "confianza": ("Confianza", 11, None),
    "observacion": ("Observación", 60, None),
    "categoria": ("Categoría", 34, None),
    "requiere_revision": ("¿Revisar?", 10, None),
}


def escribir_excel(resultado: Resultado, ruta: Path, encabezado: dict[str, str], control: dict) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    resumen = resultado.resumen()
    movimientos = resultado.movimientos_sin_pago.copy()
    movimientos["requiere_revision"] = movimientos["requiere_revision"].map({True: "Sí", False: "No"})

    conciliados = resultado.conciliados.copy()
    conciliados.insert(0, "aprobar", None)  # la completa la persona que revisa

    hojas = {
        HOJA_CONCILIADOS: conciliados,
        "A revisar": resultado.a_revisar,
        "Pagos sin movimiento": resultado.pagos_sin_movimiento,
        "Movimientos sin pago": movimientos,
    }

    with pd.ExcelWriter(ruta, engine="openpyxl") as escritor:
        _hoja_resumen(escritor, resumen, encabezado)
        for nombre, tabla in hojas.items():
            tabla.to_excel(escritor, sheet_name=nombre, index=False)
            _dar_formato(escritor.sheets[nombre], list(tabla.columns))

        hoja = escritor.sheets["Movimientos sin pago"]
        columna_revisar = list(movimientos.columns).index("requiere_revision") + 1
        for fila in range(2, hoja.max_row + 1):
            if hoja.cell(fila, columna_revisar).value == "Sí":
                for celda in hoja[fila]:
                    celda.fill = RELLENO_ALERTA

        _columna_aprobar(escritor.sheets[HOJA_CONCILIADOS])
        hoja_control = escritor.book.create_sheet(HOJA_CONTROL)
        for par in control.items():
            hoja_control.append(par)
        hoja_control.sheet_state = "hidden"
    return ruta


def _columna_aprobar(hoja: Worksheet) -> None:
    if hoja.max_row < 2:
        return
    lista = DataValidation(type="list", formula1='"Sí,No"', allow_blank=True, showErrorMessage=True)
    lista.error = "Elegí Sí o No"
    hoja.add_data_validation(lista)
    lista.add(f"A2:A{hoja.max_row}")
    for fila in range(2, hoja.max_row + 1):
        hoja.cell(fila, 1).fill = RELLENO_COMPLETAR


def _hoja_resumen(escritor: pd.ExcelWriter, resumen: pd.DataFrame, encabezado: dict[str, str]) -> None:
    libro = escritor.book
    hoja = libro.create_sheet("Resumen", 0)
    hoja["A1"] = "Conciliación bancaria"
    hoja["A1"].font = Font(size=14, bold=True)

    fila = 3
    for clave, valor in encabezado.items():
        hoja.cell(fila, 1, clave).font = Font(bold=True)
        hoja.cell(fila, 2, valor)
        fila += 1
    hoja.cell(fila, 1, "Generado").font = Font(bold=True)
    hoja.cell(fila, 2, datetime.now().strftime("%d/%m/%Y %H:%M"))

    fila += 2
    for columna, titulo in enumerate(["Concepto", "Cantidad", "Importe"], start=1):
        celda = hoja.cell(fila, columna, titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = RELLENO_ENCABEZADO
    for registro in resumen.itertuples(index=False):
        fila += 1
        hoja.cell(fila, 1, registro.concepto)
        hoja.cell(fila, 2, int(registro.cantidad))
        if pd.notna(registro.importe):
            hoja.cell(fila, 3, float(registro.importe)).number_format = FORMATO_PESOS

    fila += 2
    hoja.cell(fila, 1, "Movimientos resueltos sin intervención").font = Font(bold=True)
    celda = hoja.cell(fila, 2, resumen.attrs["porcentaje_automatico"])
    celda.number_format = "0.0%"
    celda.font = Font(bold=True)

    hoja.column_dimensions["A"].width = 58
    hoja.column_dimensions["B"].width = 34
    hoja.column_dimensions["C"].width = 16


def _dar_formato(hoja: Worksheet, columnas: list[str]) -> None:
    for indice, nombre in enumerate(columnas, start=1):
        titulo, ancho, formato = COLUMNAS.get(nombre, (nombre, 14, None))
        encabezado = hoja.cell(1, indice, titulo)
        encabezado.font = Font(bold=True, color="FFFFFF")
        encabezado.fill = RELLENO_ENCABEZADO
        encabezado.alignment = Alignment(vertical="center")
        hoja.column_dimensions[get_column_letter(indice)].width = ancho
        if formato:
            for fila in range(2, hoja.max_row + 1):
                hoja.cell(fila, indice).number_format = formato
    hoja.freeze_panes = "A2"
    if hoja.max_row > 1:
        hoja.auto_filter.ref = hoja.dimensions
