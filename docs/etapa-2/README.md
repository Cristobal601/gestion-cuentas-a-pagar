# Etapa 2: conciliación bancaria y validación de CUIT en Python

**Herramientas:** Python 3.13 · pandas · openpyxl · SQLAlchemy y psycopg 3 · PostgreSQL 17 · SOAP y firma CMS (ARCA) · pytest

**Estado:** terminada y probada contra el padrón de homologación con un certificado propio ([pasos](certificado-arca.md)).

## El problema
Una vez por mes, administración compara línea por línea el extracto del banco con los pagos registrados: unas 8 horas por mes. Además, cada proveedor nuevo se busca a mano en ARCA, unos 2 minutos por factura, y un CUIT mal tipeado puede pasar sin que nadie lo note.

## La solución
```
Extracto del banco + pagos de la base → propuesta en Excel → una persona aprueba → registro en la base
Proveedores de la base → dígito verificador → padrón de ARCA → estado guardado en la base
```

| Comando | Qué hace |
|---|---|
| `python -m conciliacion` | Empareja movimientos y pagos y genera el Excel. Solo lee la base. |
| `python -m conciliacion.registrar` | Registra las filas que una persona marcó con Sí. |
| `python -m arca` | Valida los CUIT de los proveedores. Guarda solo con `--guardar`. |

## Resultados
Con los dos extractos de ejemplo del repositorio (datos ficticios):

| Empresa y banco | Movimientos | Resueltos sin intervención | Para revisar |
|---|---|---|---|
| Distribuidora, banco A (CSV) | 8 | 7 (88 %) | 1 movimiento sin identificar |
| Estudio contable, banco B (Excel) | 9 | 8 (89 %) | 1 pago con importe distinto |

| Indicador | Antes (estimado) | Después |
|---|---|---|
| Armar la propuesta de conciliación | ~8 h por mes, con la revisión incluida | ~5 segundos, más la revisión de una persona |
| CUIT mal tipeado | Depende de que alguien lo note | Imposible: la base lo rechaza |
| Sumar un banco | Otra planilla | Un archivo YAML, sin código nuevo |

Los valores de "antes" son referencias de mercado. Los extractos de ejemplo son chicos: el porcentaje con datos reales puede ser distinto.

## Decisiones técnicas
**1. Reglas de la más segura a la menos segura.** Primero referencia e importe, después CUIT e importe, y al final importe y fecha. La última no empareja si hay más de un candidato: es mejor preguntar que adivinar.

**2. Cada banco es configuración.** Columnas, formato de fecha y de números, y clasificación de comisiones e impuestos están en `config/bancos/`.

**3. El que propone no puede registrar.** Son comandos distintos con usuarios de base distintos. Del Excel se toma solo la decisión de la persona: importes y fechas se releen del extracto y de la base.

**4. Plata en centavos enteros.** Los importes nunca se comparan como `float`.

**5. El CUIT se valida dos veces.** Primero el dígito verificador, sin conexión, en Python y como restricción en PostgreSQL. Después el padrón, que dice si existe y si está activo.

**6. Ante la duda, falla.** Si ARCA no responde o contesta algo inesperado, el comando termina con error y no guarda nada. Nunca supone que un proveedor está activo.

**7. Solo homologación.** Las direcciones de ARCA están fijas en el código: no se llega a producción cambiando una variable.

**8. El ticket de acceso se reutiliza.** Dura 12 horas y ARCA rechaza pedir otro mientras haya uno vigente, así que se guarda en `data/privado/`, fuera de Git.

## Qué se probó
- 62 tests con `pytest`, sin base ni internet: ARCA está simulada.
- El cálculo del dígito en Python y en SQL, comparado en 5.000 casos: dan lo mismo.
- `sql/08_validacion_cuit.sql` y `python -m arca` completos sobre una base temporal, con el padrón simulado.
- El circuito real en homologación (28/12/2026), con certificado propio: el WSAA entregó el ticket y el padrón A13 contestó por los cuatro proveedores de la empresa 1. Son ficticios y figuran como `no_encontrado`, que es lo esperado.

**Sin probar contra el servidor real:** las respuestas `activo` e `inactivo`, que solo se verificaron con el padrón simulado. Hace falta un CUIT que exista en la base de homologación.

## Cómo probarlo
```bash
pip install -r requirements.txt
pytest
psql -U postgres -d cuentas_a_pagar -f sql/05_datos_etapa2.sql -f sql/06_rol_conciliacion.sql -f sql/07_rol_registro.sql -f sql/08_validacion_cuit.sql
```
Asignar una contraseña a cada usuario con `\password` y completar `.env` a partir de `.env.example`. Después:
```bash
python -m conciliacion --empresa 1 --cuenta 1 --formato banco_prueba_a --extracto data/ejemplos/extractos/banco_a_distribuidora_2026-11_2026-12.csv
python -m conciliacion --empresa 2 --cuenta 2 --formato banco_prueba_b --extracto data/ejemplos/extractos/banco_b_estudio_2026-10_2026-12.xlsx
python -m arca --empresa 1 --sin-conexion
```

## Qué practiqué
- Leer y normalizar archivos de bancos con pandas, y generar un Excel para que lo use otra persona.
- Separar la lógica de la base y de los archivos, para poder probarla.
- Consumir un servicio SOAP con autenticación por certificado.
- Usuarios de base con el mínimo privilegio y transacciones todo o nada.

## Próxima etapa
Etapa 3: flujo que recibe las facturas por mail, las guarda y las registra en la base.
