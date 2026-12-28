"""Padrón A13 de ARCA: estado de un CUIT."""
from __future__ import annotations

from dataclasses import dataclass

from .configuracion import URL_PADRON, ErrorArca
from .soap import FallaSoap, llamar
from .wsaa import Ticket

SERVICIO = "ws_sr_padron_a13"
NS_A13 = "http://a13.soap.ws.server.puc.sr/"


@dataclass(frozen=True)
class Consulta:
    estado: str  # activo, inactivo o no_encontrado
    nombre: str = ""


def estado_servicio() -> dict[str, str]:
    """Método dummy: dice si el padrón funciona. No necesita certificado."""
    respuesta = llamar(URL_PADRON, NS_A13, "dummy")
    return {parte: respuesta.findtext(f"return/{parte}", "?") for parte in ("appserver", "authserver", "dbserver")}


def consultar(cuit: str, ticket: Ticket, cuit_representada: str) -> Consulta:
    """Estado del CUIT. Ante cualquier respuesta que no se entiende falla: nunca supone un estado."""
    # getPersonaV2 y no getPersona: también devuelve datos cuando la clave está inactiva.
    try:
        respuesta = llamar(URL_PADRON, NS_A13, "getPersonaV2", {
            "token": ticket.token,
            "sign": ticket.sign,
            "cuitRepresentada": cuit_representada,
            "idPersona": cuit,
        })
    except FallaSoap as falla:
        mensaje = falla.mensaje.lower()
        if "inexistente" in mensaje or "no existe persona" in mensaje:
            return Consulta("no_encontrado")
        if "se encuentra inactiva" in mensaje:
            return Consulta("inactivo")
        raise

    persona = respuesta.find("personaReturn/persona")
    if persona is None:
        raise ErrorArca(f"El padrón no devolvió datos para el CUIT {cuit}")
    if persona.findtext("idPersona") != cuit:
        raise ErrorArca(f"El padrón devolvió otra persona al consultar el CUIT {cuit}")
    clave = persona.findtext("estadoClave", "")
    if clave not in ("ACTIVO", "INACTIVO"):
        raise ErrorArca(f"Estado desconocido para el CUIT {cuit}: '{clave}'")
    nombre = persona.findtext("razonSocial") or " ".join(
        parte for parte in (persona.findtext("apellido"), persona.findtext("nombre")) if parte
    )
    return Consulta(clave.lower(), nombre)
