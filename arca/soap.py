"""Cliente SOAP mínimo: arma el sobre, lo envía y separa la respuesta del error."""
from __future__ import annotations

import xml.etree.ElementTree as ET

import requests

from .configuracion import ErrorArca

NS_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
ESPERA = (10, 30)  # segundos para conectar y para recibir la respuesta


class FallaSoap(ErrorArca):
    """El servicio contestó con un SOAP Fault."""

    def __init__(self, codigo: str, mensaje: str):
        super().__init__(f"ARCA respondió: {mensaje} ({codigo})")
        self.codigo = codigo
        self.mensaje = mensaje


def llamar(url: str, espacio: str, metodo: str, parametros: dict[str, str] | None = None,
           calificados: bool = False) -> ET.Element:
    """Llama a un método y devuelve el elemento de respuesta.

    calificados: si los parámetros llevan el espacio de nombres del servicio (WSAA sí, padrón no).
    """
    sobre = ET.Element(f"{{{NS_SOAP}}}Envelope")
    cuerpo = ET.SubElement(sobre, f"{{{NS_SOAP}}}Body")
    pedido = ET.SubElement(cuerpo, f"{{{espacio}}}{metodo}")
    for nombre, valor in (parametros or {}).items():
        ET.SubElement(pedido, f"{{{espacio}}}{nombre}" if calificados else nombre).text = valor

    try:
        respuesta = requests.post(
            url,
            data=ET.tostring(sobre, encoding="utf-8", xml_declaration=True),
            headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '""'},
            timeout=ESPERA,
        )
    except requests.RequestException as error:
        raise ErrorArca(f"No se pudo conectar con ARCA ({type(error).__name__}). Probá más tarde.") from error

    # Los SOAP Fault llegan con HTTP 500: primero se busca el XML y después se mira el código.
    try:
        contenido = ET.fromstring(respuesta.content).find(f"{{{NS_SOAP}}}Body")
    except ET.ParseError:
        contenido = None
    if contenido is None or len(contenido) == 0:
        raise ErrorArca(f"ARCA no está disponible: respondió HTTP {respuesta.status_code} sin un mensaje SOAP")
    falla = contenido.find(f"{{{NS_SOAP}}}Fault")
    if falla is not None:
        raise FallaSoap(falla.findtext("faultcode", "").split(":")[-1], falla.findtext("faultstring", "sin detalle").strip())
    if respuesta.status_code != 200:
        raise ErrorArca(f"ARCA respondió HTTP {respuesta.status_code}")
    return contenido[0]
