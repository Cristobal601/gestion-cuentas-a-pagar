"""Reglas de emparejamiento entre movimientos del banco y pagos registrados.

Se aplican de la más segura a la menos segura. Cada movimiento y cada pago se
usan una sola vez: lo que empareja una regla ya no lo ve la siguiente.

1. Referencia e importe: la referencia del pago (OP-0002) aparece en el texto del
   banco y el importe coincide. Si la referencia coincide pero el importe no, el
   par va a "A revisar": probablemente el pago se cargó mal.
2. CUIT e importe: el banco muestra el CUIT de un proveedor del pago, el importe
   coincide y la fecha está dentro de la tolerancia.
3. Importe y fecha: mismo importe dentro de la tolerancia, y solo si no hay otro
   movimiento ni otro pago con el que se pueda confundir.

Lo que no se empareja se informa: pagos sin movimiento y movimientos sin pago.
Estos últimos se clasifican con las reglas del YAML del banco (comisiones,
impuestos, cobranzas) o quedan como "sin identificar" para que los mire una persona.

Este módulo no lee archivos ni la base: recibe DataFrames y devuelve DataFrames.
Por eso se puede probar sin PostgreSQL.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd

from .configuracion import ReglaClasificacion

REGLA_REFERENCIA = "Referencia e importe"
REGLA_CUIT = "CUIT e importe"
REGLA_IMPORTE_FECHA = "Importe y fecha"
CONFIANZA = {REGLA_REFERENCIA: "Alta", REGLA_CUIT: "Alta", REGLA_IMPORTE_FECHA: "Media"}

SIN_IDENTIFICAR_DEBITO = "Débito sin identificar"
SIN_IDENTIFICAR_CREDITO = "Crédito sin identificar"

_PATRON_CUIT = re.compile(r"(?<!\d)\d{11}(?!\d)")

COLUMNAS_PAR = [
    "fila_extracto", "fecha_movimiento", "descripcion", "importe_movimiento",
    "pago_id", "fecha_pago", "referencia_pago", "proveedores", "importe_pago",
    "diferencia", "dias", "regla", "confianza",
]
COLUMNAS_PAGO = ["pago_id", "fecha", "referencia", "proveedores", "medio", "importe", "observacion"]
COLUMNAS_MOVIMIENTO = ["fila", "fecha", "descripcion", "referencia", "importe", "categoria", "requiere_revision"]


@dataclass
class Resultado:
    conciliados: pd.DataFrame
    a_revisar: pd.DataFrame
    pagos_sin_movimiento: pd.DataFrame
    movimientos_sin_pago: pd.DataFrame
    total_movimientos: int

    def resumen(self) -> pd.DataFrame:
        sin_pago = self.movimientos_sin_pago
        clasificados = sin_pago[~sin_pago["requiere_revision"]]
        debitos = clasificados[clasificados["importe"] < 0]
        creditos = clasificados[clasificados["importe"] > 0]
        sin_identificar = sin_pago[sin_pago["requiere_revision"]]
        resueltos = len(self.conciliados) + len(clasificados)
        filas = [
            ("Movimientos del extracto", self.total_movimientos, None),
            ("Conciliados con un pago", len(self.conciliados), self.conciliados["importe_movimiento"].sum()),
            ("Débitos clasificados por regla (comisiones, impuestos)", len(debitos), debitos["importe"].sum()),
            ("Créditos clasificados por regla (cobranzas)", len(creditos), creditos["importe"].sum()),
            ("A revisar: referencia igual, importe distinto", len(self.a_revisar), self.a_revisar["importe_movimiento"].sum()),
            ("Movimientos sin identificar", len(sin_identificar), sin_identificar["importe"].sum()),
            ("Pagos registrados sin movimiento en el banco", len(self.pagos_sin_movimiento), self.pagos_sin_movimiento["importe"].sum()),
        ]
        tabla = pd.DataFrame(filas, columns=["concepto", "cantidad", "importe"])
        porcentaje = resueltos / self.total_movimientos if self.total_movimientos else 1.0
        tabla.attrs["porcentaje_automatico"] = porcentaje
        return tabla


def conciliar(
    movimientos: pd.DataFrame,
    pagos: pd.DataFrame,
    tolerancia_dias: int = 3,
    reglas: Iterable[ReglaClasificacion] = (),
) -> Resultado:
    movs = movimientos.to_dict("records")
    pags = pagos.to_dict("records")
    for p in pags:
        p["fecha"] = _a_fecha(p["fecha"])

    # Solo los débitos pueden ser pagos a proveedores.
    movs_libres = {i for i, m in enumerate(movs) if m["centavos"] < 0}
    pagos_libres = set(range(len(pags)))
    conciliados: list[dict] = []
    a_revisar: list[dict] = []
    observaciones: dict[int, str] = {}

    def dias(i: int, j: int) -> int:
        return abs((movs[i]["fecha"] - pags[j]["fecha"]).days)

    def mismo_importe(i: int, j: int) -> bool:
        return -movs[i]["centavos"] == pags[j]["centavos"]

    def separar(i: int, j: int, destino: list[dict], regla: str) -> None:
        destino.append(_par(movs[i], pags[j], regla, dias(i, j)))
        movs_libres.discard(i)
        pagos_libres.discard(j)

    # Regla 1: referencia del pago en el texto del banco.
    for j in sorted(pagos_libres):
        referencia = str(pags[j].get("referencia") or "").strip()
        if not referencia:
            continue
        patron = re.compile(rf"(?<![A-Za-z0-9]){re.escape(referencia)}(?![A-Za-z0-9])", re.IGNORECASE)
        candidatos = sorted(
            (i for i in movs_libres if patron.search(_texto_movimiento(movs[i]))),
            key=lambda i: dias(i, j),
        )
        if not candidatos:
            continue
        exactos = [i for i in candidatos if mismo_importe(i, j)]
        if exactos:
            separar(exactos[0], j, conciliados, REGLA_REFERENCIA)
        else:
            separar(candidatos[0], j, a_revisar, "Referencia igual, importe distinto")

    # Regla 2: CUIT de un proveedor del pago en el texto del banco.
    for j in sorted(pagos_libres):
        cuits_pago = {c for c in str(pags[j].get("cuits") or "").split(",") if c}
        if not cuits_pago:
            continue
        candidatos = [
            i for i in movs_libres
            if mismo_importe(i, j) and dias(i, j) <= tolerancia_dias and cuits_pago & _cuits(movs[i])
        ]
        if candidatos:
            separar(min(candidatos, key=lambda i: dias(i, j)), j, conciliados, REGLA_CUIT)

    # Regla 3: mismo importe y fecha cercana, sin ambigüedad.
    for j in sorted(pagos_libres):
        candidatos = [i for i in movs_libres if mismo_importe(i, j) and dias(i, j) <= tolerancia_dias]
        if len(candidatos) == 1:
            i = candidatos[0]
            rivales = [k for k in pagos_libres if mismo_importe(i, k) and dias(i, k) <= tolerancia_dias]
            if rivales == [j]:
                separar(i, j, conciliados, REGLA_IMPORTE_FECHA)
                continue
        if candidatos:
            filas = ", ".join(str(movs[i]["fila"]) for i in sorted(candidatos))
            observaciones[j] = f"Más de un emparejamiento posible (filas {filas} del extracto): elegir a mano"

    pagos_sin_movimiento = [
        {
            "pago_id": pags[j]["pago_id"],
            "fecha": pags[j]["fecha"],
            "referencia": pags[j].get("referencia", ""),
            "proveedores": pags[j].get("proveedores", ""),
            "medio": pags[j].get("medio", ""),
            "importe": pags[j]["centavos"] / 100,
            "observacion": observaciones.get(j, "No aparece en el extracto: confirmar si el banco lo debitó"),
        }
        for j in sorted(pagos_libres, key=lambda j: (pags[j]["fecha"], pags[j]["pago_id"]))
    ]

    usados = {par["fila_extracto"] for par in conciliados + a_revisar}
    reglas = tuple(reglas)
    movimientos_sin_pago = []
    for m in movs:
        if m["fila"] in usados:
            continue
        categoria = _clasificar(m, reglas)
        movimientos_sin_pago.append(
            {
                "fila": m["fila"],
                "fecha": m["fecha"],
                "descripcion": m["descripcion"],
                "referencia": m["referencia"],
                "importe": m["centavos"] / 100,
                "categoria": categoria,
                "requiere_revision": categoria in (SIN_IDENTIFICAR_DEBITO, SIN_IDENTIFICAR_CREDITO),
            }
        )

    return Resultado(
        conciliados=_ordenar(pd.DataFrame(conciliados, columns=COLUMNAS_PAR), "fila_extracto"),
        a_revisar=_ordenar(pd.DataFrame(a_revisar, columns=COLUMNAS_PAR), "fila_extracto"),
        pagos_sin_movimiento=pd.DataFrame(pagos_sin_movimiento, columns=COLUMNAS_PAGO),
        movimientos_sin_pago=pd.DataFrame(movimientos_sin_pago, columns=COLUMNAS_MOVIMIENTO).astype(
            {"requiere_revision": bool}
        ),
        total_movimientos=len(movs),
    )


def _par(m: dict, p: dict, regla: str, dias: int) -> dict:
    importe_mov = -m["centavos"] / 100  # el débito se muestra en positivo para compararlo con el pago
    importe_pago = p["centavos"] / 100
    return {
        "fila_extracto": m["fila"],
        "fecha_movimiento": m["fecha"],
        "descripcion": m["descripcion"],
        "importe_movimiento": importe_mov,
        "pago_id": p["pago_id"],
        "fecha_pago": p["fecha"],
        "referencia_pago": p.get("referencia", ""),
        "proveedores": p.get("proveedores", ""),
        "importe_pago": importe_pago,
        "diferencia": round(importe_mov - importe_pago, 2),
        "dias": dias,
        "regla": regla,
        "confianza": CONFIANZA.get(regla, "Revisar"),
    }


def _texto_movimiento(m: dict) -> str:
    return f"{m['descripcion']} {m['referencia']}"


def _cuits(m: dict) -> set[str]:
    """CUITs que aparecen en el texto del banco, con o sin guiones (30-70999000-0)."""
    texto = re.sub(r"(?<=\d)-(?=\d)", "", _texto_movimiento(m))
    return set(_PATRON_CUIT.findall(texto))


def _clasificar(m: dict, reglas: tuple[ReglaClasificacion, ...]) -> str:
    for regla in reglas:
        if regla.patron.search(m["descripcion"]):
            return regla.categoria
    return SIN_IDENTIFICAR_DEBITO if m["centavos"] < 0 else SIN_IDENTIFICAR_CREDITO


def _a_fecha(valor) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return pd.Timestamp(valor).date()


def _ordenar(tabla: pd.DataFrame, columna: str) -> pd.DataFrame:
    return tabla.sort_values(columna, ignore_index=True)
