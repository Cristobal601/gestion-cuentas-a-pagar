"""Lee el extracto de cualquier banco y lo lleva a un formato único.

Salida: un DataFrame con una fila por movimiento y estas columnas:
    fila         número de fila en el archivo original (para rastrear errores)
    fecha        datetime.date
    descripcion  texto del banco
    referencia   número de comprobante del banco ("" si no hay)
    centavos     importe en centavos, entero. Débitos negativos, créditos positivos.
    importe      el mismo importe en pesos (float), solo para mostrar

Los importes se comparan en centavos enteros: con float, 0.1 + 0.2 != 0.3.
"""
from __future__ import annotations

import math
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

from .configuracion import ErrorConfiguracion, FormatoBanco

COLUMNAS = ["fila", "fecha", "descripcion", "referencia", "centavos", "importe"]


def leer_extracto(ruta: str | Path, formato: FormatoBanco) -> pd.DataFrame:
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el extracto {ruta}")

    if formato.tipo_archivo == "csv":
        crudo = pd.read_csv(
            ruta,
            sep=formato.separador,
            encoding=formato.encoding,
            skiprows=formato.filas_a_saltar,
            dtype=str,
            keep_default_na=False,
        )
    else:
        crudo = pd.read_excel(ruta, sheet_name=formato.hoja, skiprows=formato.filas_a_saltar, dtype=object)

    crudo.columns = [str(c).strip() for c in crudo.columns]
    faltan = [enc for enc in formato.columnas.values() if enc not in crudo.columns]
    if faltan:
        raise ErrorConfiguracion(
            f"El extracto no tiene las columnas {faltan} que pide el formato '{formato.clave}'. "
            f"Columnas encontradas: {list(crudo.columns)}"
        )

    col = formato.columnas
    movimientos = []
    for i, registro in enumerate(crudo.to_dict("records")):
        fila = formato.filas_a_saltar + i + 2  # +1 por el encabezado, +1 porque Excel cuenta desde 1
        fecha = convertir_fecha(registro[col["fecha"]], formato.formato_fecha)
        if fecha is None:
            continue  # títulos, subtotales, "Saldo final", filas en blanco

        try:
            if "importe" in col:
                centavos = a_centavos(registro[col["importe"]], formato)
            else:
                centavos = a_centavos(registro[col["credito"]], formato) - a_centavos(registro[col["debito"]], formato)
        except ValueError as error:
            raise ValueError(f"Fila {fila} de {ruta.name}: {error}") from error
        if centavos == 0:
            continue

        movimientos.append(
            {
                "fila": fila,
                "fecha": fecha,
                "descripcion": _texto(registro[col["descripcion"]]),
                "referencia": _texto(registro[col["referencia"]]) if "referencia" in col else "",
                "centavos": centavos,
                "importe": centavos / 100,
            }
        )

    return pd.DataFrame(movimientos, columns=COLUMNAS)


def convertir_fecha(valor, formato_fecha: str | None) -> date | None:
    """Devuelve la fecha o None si la celda no es una fecha (así se saltean títulos y totales)."""
    if _vacio(valor):
        return None
    if isinstance(valor, datetime):  # incluye pd.Timestamp
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    try:
        if formato_fecha:
            return datetime.strptime(texto, formato_fecha).date()
        return pd.to_datetime(texto, dayfirst=True).date()
    except (ValueError, TypeError):
        return None


def a_centavos(valor, formato: FormatoBanco) -> int:
    """Convierte '-1.234,56', '(1.234,56)', 1234.56 o vacío a centavos enteros."""
    if _vacio(valor):
        return 0
    if isinstance(valor, (int, float)):
        numero = Decimal(str(valor))
    else:
        texto = str(valor).strip().replace("$", "").replace(" ", "")
        negativo = (texto.startswith("(") and texto.endswith(")")) or texto.endswith("-")
        texto = texto.strip("()").rstrip("-")
        if formato.separador_miles:
            texto = texto.replace(formato.separador_miles, "")
        texto = texto.replace(formato.separador_decimal, ".")
        try:
            numero = Decimal(texto)
        except InvalidOperation:
            raise ValueError(f"importe inválido: {valor!r}") from None
        if negativo:
            numero = -abs(numero)
    return int((numero * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _vacio(valor) -> bool:
    if valor is None or valor is pd.NaT:
        return True
    if isinstance(valor, float) and math.isnan(valor):
        return True
    return isinstance(valor, str) and not valor.strip()


def _texto(valor) -> str:
    return "" if _vacio(valor) else str(valor).strip()
