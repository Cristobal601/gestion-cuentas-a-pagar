"""ARCA se simula: estos tests no usan internet ni un certificado real."""
import base64
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from xml.sax.saxutils import escape

import pytest
import requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from arca import configuracion, padron, soap, wsaa
from arca.configuracion import Credenciales, ErrorArca
from arca.wsaa import Ticket

TICKET = Ticket("tok", "firma", "2099-01-01T00:00:00-03:00")
CUIT = "30712345671"


def crear_credenciales(carpeta, nombre="a"):
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    dn = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "prueba")])
    ahora = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(dn).issuer_name(dn).public_key(clave.public_key())
            .serial_number(1).not_valid_before(ahora - timedelta(days=1)).not_valid_after(ahora + timedelta(days=1))
            .sign(clave, hashes.SHA256()))
    ruta_cert, ruta_clave = carpeta / f"{nombre}.crt", carpeta / f"{nombre}.key"
    ruta_cert.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    ruta_clave.write_bytes(clave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return Credenciales(ruta_cert, ruta_clave, CUIT)


@pytest.fixture(scope="module")
def credenciales(tmp_path_factory):
    return crear_credenciales(tmp_path_factory.mktemp("cert"))


@pytest.fixture
def arca(monkeypatch):
    """Reemplaza la red: se cargan respuestas y quedan anotados los pedidos."""
    simulado = SimpleNamespace(respuestas=[], pedidos=[])

    def post(url, data, **_):
        simulado.pedidos.append((url, data.decode()))
        estado, cuerpo = simulado.respuestas.pop(0)
        return SimpleNamespace(status_code=estado, content=cuerpo.encode())

    monkeypatch.setattr(soap.requests, "post", post)
    return simulado


def sobre(contenido):
    return f'<s:Envelope xmlns:s="{soap.NS_SOAP}"><s:Body>{contenido}</s:Body></s:Envelope>'


def falla(mensaje, codigo="soap:Server"):
    return 500, sobre(f"<s:Fault><faultcode>{codigo}</faultcode><faultstring>{mensaje}</faultstring></s:Fault>")


def persona(datos, cuit=CUIT):
    return 200, sobre(
        f'<n:getPersonaV2Response xmlns:n="{padron.NS_A13}"><personaReturn><persona>{datos}'
        f"<idPersona>{cuit}</idPersona></persona></personaReturn></n:getPersonaV2Response>"
    )


def login(vence):
    ticket = (f"<loginTicketResponse><header><expirationTime>{vence.isoformat()}</expirationTime></header>"
              "<credentials><token>T</token><sign>S</sign></credentials></loginTicketResponse>")
    return 200, sobre(f'<loginCmsResponse xmlns="{wsaa.NS_WSAA}"><loginCmsReturn>{escape(ticket)}</loginCmsReturn></loginCmsResponse>')


def test_padron_activo_e_inactivo(arca):
    arca.respuestas = [
        persona("<estadoClave>ACTIVO</estadoClave><razonSocial>Sur SA</razonSocial>"),
        persona("<estadoClave>INACTIVO</estadoClave><apellido>PEREZ</apellido><nombre>ANA</nombre>"),
    ]
    assert padron.consultar(CUIT, TICKET, CUIT) == padron.Consulta("activo", "Sur SA")
    assert padron.consultar(CUIT, TICKET, CUIT) == padron.Consulta("inactivo", "PEREZ ANA")
    url, pedido = arca.pedidos[0]
    assert url == configuracion.URL_PADRON
    assert "<token>tok</token><sign>firma</sign>" in pedido and f"<idPersona>{CUIT}</idPersona>" in pedido


def test_padron_errores_que_son_un_resultado(arca):
    arca.respuestas = [
        falla("La Clave (CUIT/CUIL) consultada es inexistente"),
        falla("La clave (CUIT/CUIL) consultada se encuentra INACTIVA"),
    ]
    assert padron.consultar(CUIT, TICKET, CUIT).estado == "no_encontrado"
    assert padron.consultar(CUIT, TICKET, CUIT).estado == "inactivo"


@pytest.mark.parametrize("respuesta", [
    falla("No autorizado, par token/sign invalido."),
    (500, "<html><body>JBoss error</body>"),
    (200, "<html><body>mantenimiento</body></html>"),
    persona(""),
    persona("<estadoClave>OTRO</estadoClave>"),
    persona("<estadoClave>ACTIVO</estadoClave>", cuit="20281234561"),
])
def test_padron_nunca_supone_un_estado(arca, respuesta):
    arca.respuestas = [respuesta]
    with pytest.raises(ErrorArca):
        padron.consultar(CUIT, TICKET, CUIT)


def test_sin_conexion_da_error_claro(monkeypatch):
    def post(*_, **__):
        raise requests.ConnectionError("detalle interno")
    monkeypatch.setattr(soap.requests, "post", post)
    with pytest.raises(ErrorArca, match="No se pudo conectar"):
        padron.estado_servicio()


def test_ticket_se_reutiliza_mientras_esta_vigente(arca, credenciales, tmp_path):
    ahora = datetime.now(timezone.utc)
    arca.respuestas = [login(ahora + timedelta(hours=12))]
    primero = wsaa.obtener_ticket("ws_sr_padron_a13", credenciales, tmp_path)
    assert wsaa.obtener_ticket("ws_sr_padron_a13", credenciales, tmp_path) == primero
    assert (primero.token, primero.sign, len(arca.pedidos)) == ("T", "S", 1)


def test_ticket_vencido_o_de_otro_certificado_se_pide_de_nuevo(arca, credenciales, tmp_path):
    ahora = datetime.now(timezone.utc)
    arca.respuestas = [login(ahora - timedelta(hours=1)), login(ahora + timedelta(hours=12)), login(ahora + timedelta(hours=12))]
    wsaa.obtener_ticket("ws_sr_padron_a13", credenciales, tmp_path)
    wsaa.obtener_ticket("ws_sr_padron_a13", credenciales, tmp_path)
    wsaa.obtener_ticket("ws_sr_padron_a13", crear_credenciales(tmp_path, "b"), tmp_path)
    assert len(arca.pedidos) == 3


def test_ticket_vigente_perdido(arca, credenciales, tmp_path):
    arca.respuestas = [falla("El CEE ya posee un TA valido", "ns1:coe.alreadyAuthenticated")]
    with pytest.raises(ErrorArca, match="esperar"):
        wsaa.obtener_ticket("ws_sr_padron_a13", credenciales, tmp_path)


def test_firma_incluye_el_pedido(credenciales):
    pedido = wsaa.armar_pedido("ws_sr_padron_a13", datetime.now(timezone.utc))
    assert pedido in base64.b64decode(wsaa.firmar(pedido, credenciales))


def test_certificado_y_clave_tienen_que_corresponder(credenciales, tmp_path):
    otra = crear_credenciales(tmp_path, "b")
    with pytest.raises(ErrorArca, match="no corresponde"):
        wsaa.firmar(b"x", Credenciales(credenciales.certificado, otra.clave, CUIT))


def test_rechaza_produccion(monkeypatch):
    monkeypatch.setenv("ARCA_ENTORNO", "produccion")
    with pytest.raises(ErrorArca, match="solo usa homologacion"):
        configuracion.exigir_homologacion()
