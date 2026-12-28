"""WSAA: cambia el certificado por un ticket de acceso (token y sign) para un servicio.

El ticket dura 12 horas y ARCA rechaza pedir otro mientras haya uno vigente,
por eso se guarda en disco y se reutiliza.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.serialization import pkcs7

from .configuracion import URL_WSAA, Credenciales, ErrorArca
from .soap import FallaSoap, llamar

NS_WSAA = "http://wsaa.view.sua.dvadac.desein.afip.gov"
CARPETA_TICKETS = Path("data/privado/arca")  # fuera de Git
MARGEN = timedelta(minutes=10)


@dataclass(frozen=True)
class Ticket:
    token: str
    sign: str
    vence: str  # ISO 8601 con zona horaria

    def vigente(self, ahora: datetime) -> bool:
        return datetime.fromisoformat(self.vence) - MARGEN > ahora


def armar_pedido(servicio: str, ahora: datetime) -> bytes:
    """XML del pedido (TRA). Se genera unos minutos hacia atrás por si el reloj está adelantado."""
    raiz = ET.Element("loginTicketRequest", version="1.0")
    encabezado = ET.SubElement(raiz, "header")
    ET.SubElement(encabezado, "uniqueId").text = str(int(ahora.timestamp()))
    ET.SubElement(encabezado, "generationTime").text = (ahora - MARGEN).isoformat(timespec="seconds")
    ET.SubElement(encabezado, "expirationTime").text = (ahora + MARGEN).isoformat(timespec="seconds")
    ET.SubElement(raiz, "service").text = servicio
    return ET.tostring(raiz, encoding="utf-8", xml_declaration=True)


def firmar(pedido: bytes, credenciales: Credenciales) -> str:
    """Firma el pedido en formato CMS, con el contenido incluido, y lo pasa a base64."""
    try:
        certificado = x509.load_pem_x509_certificate(credenciales.certificado.read_bytes())
        clave = serialization.load_pem_private_key(credenciales.clave.read_bytes(), password=None)
    except (ValueError, TypeError) as error:
        raise ErrorArca("No se pudo leer el certificado o la clave: tienen que ser PEM y la clave no llevar contraseña") from error
    if certificado.public_key() != clave.public_key():
        raise ErrorArca("El certificado no corresponde a la clave privada")
    cms = (
        pkcs7.PKCS7SignatureBuilder()
        .set_data(pedido)
        .add_signer(certificado, clave, hashes.SHA256())
        .sign(serialization.Encoding.DER, [pkcs7.PKCS7Options.Binary])
    )
    return base64.b64encode(cms).decode()


def leer_respuesta(xml: str) -> Ticket:
    try:
        raiz = ET.fromstring(xml.encode())
    except ET.ParseError as error:
        raise ErrorArca("El WSAA devolvió un ticket ilegible") from error
    valores = [raiz.findtext(ruta) for ruta in ("credentials/token", "credentials/sign", "header/expirationTime")]
    if not all(valores):
        raise ErrorArca("El WSAA devolvió un ticket incompleto")
    return Ticket(*valores)


def _archivo(servicio: str, credenciales: Credenciales, carpeta: Path) -> Path:
    # Con otro certificado el ticket guardado no sirve: la huella va en el nombre.
    huella = hashlib.sha256(credenciales.certificado.read_bytes()).hexdigest()[:12]
    return carpeta / f"ticket_{servicio}_{huella}.json"


def obtener_ticket(servicio: str, credenciales: Credenciales, carpeta: Path = CARPETA_TICKETS) -> Ticket:
    ahora = datetime.now(timezone.utc)
    archivo = _archivo(servicio, credenciales, carpeta)
    if archivo.exists():
        try:
            guardado = Ticket(**json.loads(archivo.read_text(encoding="utf-8")))
            if guardado.vigente(ahora):
                return guardado
        except (ValueError, TypeError):
            pass  # archivo dañado: se pide otro

    cms = firmar(armar_pedido(servicio, ahora), credenciales)
    try:
        respuesta = llamar(URL_WSAA, NS_WSAA, "loginCms", {"in0": cms}, calificados=True)
    except FallaSoap as falla:
        if "alreadyAuthenticated" in falla.codigo:
            raise ErrorArca(
                f"ARCA ya entregó un ticket vigente que no está en {carpeta}. Hay que esperar a que venza (12 h como máximo)."
            ) from falla
        raise
    ticket = leer_respuesta(respuesta.findtext(f"{{{NS_WSAA}}}loginCmsReturn") or "")

    carpeta.mkdir(parents=True, exist_ok=True)
    temporal = archivo.with_suffix(".tmp")
    temporal.write_text(json.dumps(asdict(ticket)), encoding="utf-8")
    os.replace(temporal, archivo)
    return ticket
