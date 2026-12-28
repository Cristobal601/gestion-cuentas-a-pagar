# Gestión de cuentas a pagar

Sistema multiempresa que automatiza el circuito de cuentas a pagar de una pyme: desde que llega una factura hasta que se paga y se concilia con el banco.

## Problema
En una pyme típica, administración hace todo a mano: baja las facturas del mail, verifica proveedores en ARCA, compara el extracto bancario con los pagos y arma el reporte mensual. Son muchas horas repetitivas y con errores frecuentes.

## Metas
| Tarea | Antes (estimado) | Meta |
|---|---|---|
| Carga de una factura | 5 min | menos de 30 s |
| Conciliación mensual | 8 h | 15 min |
| Facturas duplicadas o con CUIT inválido | frecuentes | 0 |
| Consultas de proveedores sin intervención humana | 0% | 80% |

## Etapas
| Etapa | Pieza | Estado |
|---|---|---|
| 1. Datos | Base multiempresa y reporte mensual de gastos (Power Query, SQL) | [Terminada](docs/etapa-1/README.md) |
| 2. Python | Conciliación bancaria y validación de CUIT | [Código terminado, falta probar con certificado de ARCA](docs/etapa-2/README.md) |
| 3. Orquestación | Facturas por mail con n8n o Power Automate | Pendiente |
| 4. IA | Extracción de datos de facturas PDF | Pendiente |
| 5. Agente | Consultas de proveedores con RAG | Pendiente |
| 6. RPA y reportes | Robot de descarga de extractos y dashboard en Power BI | Pendiente |

## Conciliación bancaria
1. `python -m conciliacion --empresa 1 --cuenta 1 --formato banco_prueba_a --extracto <archivo>` genera un Excel con la propuesta. Solo lee la base.
2. Una persona revisa la hoja Conciliados, marca Sí en la columna `¿Aprobar?` y guarda.
3. `python -m conciliacion.registrar <planilla.xlsx>` registra solo lo aprobado, con otro usuario de base. Es todo o nada y se puede repetir sin duplicar.

Los usuarios se crean con `sql/06_rol_conciliacion.sql` y `sql/07_rol_registro.sql`.

## Validación de CUIT
`python -m arca --empresa 1` controla el dígito verificador y consulta el padrón de ARCA (homologación). Con `--guardar` actualiza el estado de cada proveedor, y con `--sin-conexion` valida solo el dígito. El usuario se crea con `sql/08_validacion_cuit.sql` y el certificado se obtiene con [esta guía](docs/etapa-2/certificado-arca.md).

## Documentación
- [Proceso actual (BPMN AS-IS)](docs/procesos/README.md)

## Reglas
- Cada tabla lleva `empresa_id` y cada consulta filtra por él.
- Las diferencias entre clientes y bancos se resuelven con configuración.
- Credenciales en variables de entorno (ver `.env.example`), nunca en el código.
- Pagos y datos sensibles requieren aprobación humana.
- ARCA: solo entorno de homologación.
