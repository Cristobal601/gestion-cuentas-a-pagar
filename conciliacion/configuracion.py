"""Carga y valida el formato de extracto de cada banco (config/bancos/*.yaml).

Cada banco exporta el extracto distinto. En vez de escribir un lector por banco,
las diferencias se describen en un YAML y un único lector las interpreta.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

CARPETA_BANCOS = Path(__file__).resolve().parent.parent / "config" / "bancos"


class ErrorConfiguracion(Exception):
    """El YAML del banco o el archivo del extracto no tienen lo que se espera."""


@dataclass(frozen=True)
class ReglaClasificacion:
    patron: re.Pattern[str]
    categoria: str


@dataclass(frozen=True)
class FormatoBanco:
    clave: str
    nombre: str
    tipo_archivo: str                 # "csv" o "excel"
    columnas: dict[str, str]          # nombre interno -> encabezado en el archivo
    filas_a_saltar: int = 0
    separador: str = ","
    encoding: str = "utf-8"
    hoja: str | int = 0
    formato_fecha: str | None = None
    separador_decimal: str = ","
    separador_miles: str = "."
    tolerancia_dias: int = 3
    reglas: tuple[ReglaClasificacion, ...] = ()


def cargar_formato(clave: str, carpeta: Path = CARPETA_BANCOS) -> FormatoBanco:
    ruta = carpeta / f"{clave}.yaml"
    if not ruta.exists():
        disponibles = ", ".join(sorted(p.stem for p in carpeta.glob("*.yaml"))) or "ninguno"
        raise ErrorConfiguracion(f"No existe el formato '{clave}'. Disponibles: {disponibles}")
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    return formato_desde_dict(clave, datos)


def formato_desde_dict(clave: str, datos: dict) -> FormatoBanco:
    archivo = datos.get("archivo") or {}
    columnas = {str(k): str(v) for k, v in (datos.get("columnas") or {}).items()}
    numeros = datos.get("numeros") or {}

    tipo = archivo.get("tipo")
    if tipo not in ("csv", "excel"):
        raise ErrorConfiguracion(f"[{clave}] archivo.tipo tiene que ser 'csv' o 'excel', no {tipo!r}")

    faltan = [c for c in ("fecha", "descripcion") if c not in columnas]
    if faltan:
        raise ErrorConfiguracion(f"[{clave}] faltan columnas obligatorias: {', '.join(faltan)}")

    una_columna = "importe" in columnas
    dos_columnas = "debito" in columnas and "credito" in columnas
    if una_columna == dos_columnas:
        raise ErrorConfiguracion(
            f"[{clave}] definir 'importe' (una columna con signo) o el par 'debito' y 'credito', no ambos"
        )

    try:
        reglas = tuple(
            ReglaClasificacion(re.compile(r["patron"], re.IGNORECASE), str(r["categoria"]))
            for r in datos.get("clasificacion") or []
        )
    except (KeyError, TypeError, re.error) as error:
        raise ErrorConfiguracion(f"[{clave}] regla de clasificación inválida: {error}") from error

    return FormatoBanco(
        clave=clave,
        nombre=str(datos.get("nombre", clave)),
        tipo_archivo=tipo,
        columnas=columnas,
        filas_a_saltar=int(archivo.get("filas_a_saltar", 0)),
        separador=str(archivo.get("separador", ",")),
        encoding=str(archivo.get("encoding", "utf-8")),
        hoja=archivo.get("hoja", 0),
        formato_fecha=datos.get("formato_fecha"),
        separador_decimal=str(numeros.get("separador_decimal", ",")),
        separador_miles=str(numeros.get("separador_miles", ".")),
        tolerancia_dias=int(datos.get("tolerancia_dias", 3)),
        reglas=reglas,
    )
