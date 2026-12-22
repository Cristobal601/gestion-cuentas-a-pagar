# Proceso de cuentas a pagar: situación actual (AS-IS)

Cómo resuelve hoy una pyme típica el circuito de cuentas a pagar, todo a mano. Es la línea de base contra la que se mide cada automatización.

![Proceso AS-IS](cuentas-a-pagar-as-is.svg)

El archivo editable es [`cuentas-a-pagar-as-is.bpmn`](cuentas-a-pagar-as-is.bpmn) (BPMN 2.0). Se abre en [demo.bpmn.io](https://demo.bpmn.io) o en Camunda Modeler.

## Participantes
| Carril | Rol |
|---|---|
| Administración | Recibe, carga y valida facturas, paga, concilia y reporta |
| Dueño | Aprueba los pagos que superan el monto límite |

## Puntos de dolor
| # | Tarea | Problema | Tiempo estimado |
|---|---|---|---|
| 1 | Descargar PDF y cargar en Excel | Tipeo manual, errores de monto y fecha | ~5 min por factura |
| 2 | Verificar CUIT y duplicados | Consulta manual en ARCA, duplicados que pasan | ~2 min por factura |
| 3 | Aprobar pago | El dueño aprueba por mail o en persona, sin registro | variable |
| 4 | Descargar extracto y conciliar | Comparación renglón por renglón | ~8 h por mes |
| 5 | Armar reporte mensual | Se rehace a mano todos los meses | ~2 h por mes |
| 6 | Consultas de proveedores (fuera del diagrama) | Interrumpen el trabajo para responder "¿cuándo me pagan?" | ~3 h por semana |

Los tiempos son estimaciones de referencia. Hay que validarlos con alguien que trabaje en administración.

## Qué etapa del proyecto resuelve cada punto
| Punto | Etapa | Cómo |
|---|---|---|
| 1 | 3 y 4 | Flujo que toma la factura del mail y la IA extrae proveedor, CUIT, monto y fecha |
| 2 | 2 | Validación automática de CUIT contra ARCA (homologación) y control de duplicados en la base |
| 3 | 3 | Aprobación con registro: quién aprobó, cuándo y por qué monto |
| 4 | 2 y 6 | Script de conciliación y robot que descarga el extracto |
| 5 | 1 y 6 | Reporte que se actualiza con un clic y dashboard en Power BI |
| 6 | 5 | Agente que responde consultas con los datos de la base y escala lo que no sabe |

## Datos que maneja el proceso
Salen del diagrama y son la base del esquema de la etapa 1:

- **Empresa**: CUIT, banco, monto límite de aprobación.
- **Proveedor**: CUIT, razón social, condición de IVA, estado en ARCA.
- **Factura**: proveedor, tipo, punto de venta y número, fecha, vencimiento, importe, estado (recibida, rechazada, aprobada, pagada).
- **Aprobación**: factura, quién aprobó, fecha.
- **Pago**: factura, fecha, importe, medio.
- **Movimiento bancario**: fecha, descripción, importe, pago conciliado.

## Preguntas para validar el relevamiento
- ¿Cuál es el monto a partir del cual el dueño aprueba los pagos?
- ¿Se paga cada factura por separado o en tandas semanales?
- ¿Qué pasa si el dueño no aprueba un pago?
- ¿Hay retenciones (IVA, Ganancias, IIBB) al momento de pagar?
- ¿Cuántas facturas por mes entran y cuántos movimientos tiene el extracto?
