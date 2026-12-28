"""Configuración de ARCA desde variables de entorno. Solo admite homologación."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from .cuit import es_valido, normalizar

# Fijas a propósito: para apuntar a producción hay que cambiar el código, no una variable.
URL_WSAA = "https://wsaahomo.afip.gov.ar/ws/services/LoginCms"
URL_PADRON = "https://awshomo.afip.gov.ar/sr-padron/webservices/personaServiceA13"


class ErrorArca(RuntimeError):
    """ARCA no respondió, rechazó el pedido o falta configuración."""


@dataclass(frozen=True)
class Credenciales:
    certificado: Path
    clave: Path
    cuit_representada: str


def exigir_homologacion() -> None:
    load_dotenv()
    entorno = os.environ.get("ARCA_ENTORNO", "homologacion")
    if entorno != "homologacion":
        raise ErrorArca(f"ARCA_ENTORNO={entorno}: este proyecto solo usa homologacion")


def cargar_credenciales() -> Credenciales:
    exigir_homologacion()
    valores = {}
    for variable in ("ARCA_CERT_PATH", "ARCA_KEY_PATH", "ARCA_CUIT_REPRESENTADA"):
        valores[variable] = os.environ.get(variable, "").strip()
        if not valores[variable]:
            raise ErrorArca(f"Falta {variable} en .env. Los pasos están en docs/etapa-2/certificado-arca.md")
    for variable in ("ARCA_CERT_PATH", "ARCA_KEY_PATH"):
        if not Path(valores[variable]).is_file():
            raise ErrorArca(f"{variable} apunta a un archivo que no existe: {valores[variable]}")
    cuit = normalizar(valores["ARCA_CUIT_REPRESENTADA"])
    if not es_valido(cuit):
        raise ErrorArca("ARCA_CUIT_REPRESENTADA no es un CUIT válido")
    return Credenciales(Path(valores["ARCA_CERT_PATH"]), Path(valores["ARCA_KEY_PATH"]), cuit)
