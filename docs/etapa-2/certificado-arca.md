# Certificado de homologación de ARCA

Hace falta una sola vez. Se necesita clave fiscal de persona física. La clave privada no se comparte ni se sube a Git: `data/privado/` está excluida.

## 1. Generar la clave y el pedido
En PowerShell, desde la raíz del repositorio. Reemplazar `NOMBRE` y `20XXXXXXXXX` por los propios. En `serialNumber` va la palabra CUIT, un espacio y los 11 números.

```powershell
New-Item -ItemType Directory -Force data/privado/arca
$openssl = "C:\Program Files\Git\usr\bin\openssl.exe"
& $openssl genrsa -out data/privado/arca/homologacion.key 2048
& $openssl req -new -key data/privado/arca/homologacion.key -subj "/C=AR/O=NOMBRE/CN=cuentas-a-pagar/serialNumber=CUIT 20XXXXXXXXX" -out data/privado/arca/homologacion.csr
```

## 2. Obtener el certificado
1. Entrar a ARCA con clave fiscal y adherir el servicio **WSASS** desde el Administrador de Relaciones de Clave Fiscal ([instructivo](https://www.afip.gob.ar/ws/WSASS/WSASS_como_adherirse.pdf)).
2. En WSASS, elegir **Nuevo Certificado**, poner un alias y pegar el contenido de `homologacion.csr`.
3. Copiar el certificado que devuelve en `data/privado/arca/homologacion.crt`.

## 3. Autorizar el servicio
En WSASS, elegir **Crear Autorización a Servicio**: el alias anterior, el CUIT propio como CUIT representado y el servicio `ws_sr_padron_a13`.

## 4. Completar `.env`
```
ARCA_ENTORNO=homologacion
ARCA_CERT_PATH=data/privado/arca/homologacion.crt
ARCA_KEY_PATH=data/privado/arca/homologacion.key
ARCA_CUIT_REPRESENTADA=20XXXXXXXXX
```
También hace falta `DATABASE_URL_ARCA`: la contraseña del usuario se asigna con `psql -U postgres -h localhost -d cuentas_a_pagar -c "\password validacion_cuit"`.

## 5. Probar
```powershell
python -m arca --probar-conexion
python -m arca --empresa 1
```
Los proveedores de ejemplo son ficticios, así que lo esperable es que figuren como `no_encontrado`. Por eso conviene no usar `--guardar` con ellos.

## Errores frecuentes
| Mensaje | Causa |
|---|---|
| `coe.notAuthorized` | Falta la autorización del paso 3 |
| `cms.cert.untrusted` | El certificado no es de homologación |
| `xml.generationTime.invalid` | El reloj de la computadora está mal |
| ARCA ya entregó un ticket vigente | Se borró el ticket guardado: hay que esperar a que venza |
| ARCA no está disponible | El servidor de homologación está caído: probar más tarde |

Fuentes: [manual de WSASS](https://www.afip.gob.ar/ws/WSASS/html/index.html), [WSAA](https://www.afip.gob.ar/ws/documentacion/wsaa.asp) y [padrón A13](https://www.afip.gob.ar/ws/ws-padron-a13/manual-ws-sr-padron-a13-v1.4.pdf).
