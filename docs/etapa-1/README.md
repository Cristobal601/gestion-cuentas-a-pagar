# Etapa 1: base de datos multiempresa y reporte mensual de gastos

**Herramientas:** BPMN 2.0 · PostgreSQL 17 · SQL · Power Query (M) · Power BI (DAX) · Git

## El problema
En una pyme, administración arma a mano el reporte mensual de gastos para el dueño: copia las facturas de un Excel, las clasifica y suma por rubro. Lleva unas 2 horas por mes, se rehace desde cero cada vez y depende de que nadie haya cargado una factura dos veces o con un monto mal tipeado.

## La solución
Una base de datos que guarda las facturas de varias empresas con reglas que impiden los errores típicos, y un reporte que se actualiza con un clic.

```
Proceso relevado (BPMN) → PostgreSQL (10 tablas) → Vista SQL → Power Query → Power BI
```

**Prueba de actualización con un clic:** con el reporte abierto, la tarjeta *Gasto mes actual* muestra $535.000 para diciembre. Se carga una factura nueva en la base (`sql/demo/cargar_factura_demo.sql`, $120.000 netos de insumos de oficina), se aprieta **Actualizar** en Power BI y la tarjeta pasa a $655.000, el gráfico suma el rubro nuevo y la variación contra noviembre cambia de −15,1 % a +4,0 %. No hay ningún paso manual entre la base y el reporte.

## Resultados
| Indicador | Antes (estimado) | Después |
|---|---|---|
| Armar el reporte mensual | ~2 h por mes | 1 clic (segundos) |
| Facturas duplicadas | Dependen de que alguien las detecte | Imposibles: la base las rechaza |
| Totales mal sumados | Se descubren tarde, si se descubren | La base los rechaza al cargar |
| Agregar una empresa nueva | Otro Excel | Una fila en `empresa`, sin código nuevo |

Los valores de "antes" son referencias de mercado; se van a validar con alguien que trabaje en administración.

## Decisiones técnicas
**1. Aislamiento por empresa en la base, no en el código.**
Todas las tablas tienen `empresa_id` y las claves foráneas son compuestas `(empresa_id, id)`. Así PostgreSQL impide que una factura de una empresa apunte a un proveedor o a un pago de otra, aunque el código tenga un error.

**2. Las metas del negocio como restricciones.**
La factura es única por proveedor, tipo, punto de venta y número, y el total tiene que ser neto + IVA + otros. Se probaron 7 casos inválidos y la base rechazó los 7 ([detalle](../datos/README.md#pruebas-de-integridad)).

**3. El gasto es el importe neto.**
Para un responsable inscripto el IVA y las percepciones son crédito fiscal, no gasto. La vista `cxp.v_gasto_mensual` suma el neto y excluye las facturas rechazadas.

**4. Mínimo privilegio.**
Power BI se conecta con `reporte_lectura`, un usuario que solo puede leer la vista del reporte: no ve las tablas ni puede modificar datos.

**5. El filtro se ejecuta en la base.**
El parámetro `EmpresaId` elige la empresa y Power Query lo traduce a un `WHERE` en PostgreSQL (plegado de consultas), así que solo viajan los datos necesarios.

**6. Variación contra el mes calendario.**
La medida DAX compara con `EDATE(mes, -1)` y no con la fila anterior: si un rubro no tuvo gasto el mes pasado, no lo compara con uno más viejo.

**7. Todo versionado como texto.**
El reporte se guarda como proyecto de Power BI (`.pbip`): cada visual, medida y consulta es un archivo de texto en Git.

## Qué hay en el repositorio
| Carpeta | Contenido |
|---|---|
| [`docs/procesos/`](../procesos/README.md) | Proceso actual en BPMN, puntos de dolor y datos que maneja |
| [`docs/datos/`](../datos/README.md) | Modelo entidad-relación, decisiones de diseño y pruebas |
| [`sql/`](../../sql) | Esquema, datos de prueba, vista del reporte y usuario de solo lectura |
| [`reportes/`](../../reportes/README.md) | Reporte de Power BI, consultas M y medidas DAX |

## Cómo probarlo
```bash
psql -U postgres -c "CREATE DATABASE cuentas_a_pagar"
psql -U postgres -d cuentas_a_pagar -f sql/01_esquema.sql -f sql/02_datos_prueba.sql -f sql/03_reporte_gastos.sql -f sql/04_rol_reporte.sql
psql -U postgres -d cuentas_a_pagar -c "\password reporte_lectura"
```
Después abrir `reportes/gasto-mensual.pbip` en Power BI Desktop, ingresar con `reporte_lectura` y apretar **Actualizar**. Para repetir la demo: `sql/demo/cargar_factura_demo.sql` y `sql/demo/quitar_factura_demo.sql`.

## Qué aprendí
- Diseñar un modelo multiempresa donde la integridad la garantiza la base de datos.
- Traducir reglas de negocio (duplicados, IVA como crédito fiscal, aprobaciones) a restricciones y consultas.
- Conectar Power Query a PostgreSQL con un usuario de solo lectura y verificar el plegado de consultas.
- Medidas DAX con contexto de filtro (`CALCULATE`, `EDATE`, `DIVIDE`) y reportes versionados con `.pbip`.

## Próxima etapa
Etapa 2: script en Python que concilia el extracto bancario contra los pagos y valida CUIT contra ARCA (homologación).
