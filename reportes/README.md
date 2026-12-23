# Reporte mensual de gastos (etapa 1)

Reporte en Power BI Desktop que muestra el gasto por mes y por rubro de una empresa. Se actualiza con un clic desde la base PostgreSQL.

## Cómo funciona
```
PostgreSQL (cxp.v_gasto_mensual) → Power Query (filtro por EmpresaId) → Power BI
```
- La vista calcula el gasto neto (sin IVA ni percepciones) y excluye las facturas rechazadas.
- El parámetro `EmpresaId` elige la empresa. Cambiarlo no requiere tocar la consulta.
- El filtro se pliega a PostgreSQL como `WHERE empresa_id = ...`: solo viajan los datos de esa empresa.
- La conexión usa el usuario `reporte_lectura`, que solo puede leer la vista ([sql/04_rol_reporte.sql](../sql/04_rol_reporte.sql)).

## Archivos
| Archivo | Qué es |
|---|---|
| `gasto-mensual.pbip` | El reporte como proyecto de Power BI: se abre con doble clic |
| `gasto-mensual.Report/` | Páginas y visuales en formato PBIR (un `visual.json` por gráfico) |
| `gasto-mensual.SemanticModel/` | Modelo de datos en TMDL: consultas, columnas y medidas DAX |
| `medidas.dax` | Las medidas del reporte, explicadas |
| `power-query/` | Parámetro `EmpresaId` y consulta `GastoMensual` en lenguaje M |

El reporte se guarda como proyecto (`.pbip`) y no como `.pbix`: todo queda en archivos de texto, así Git muestra qué cambió en cada visual o medida. La caché local (`.pbi/cache.abf`) queda fuera del repositorio.

## Página del reporte
- Título dinámico con el nombre de la empresa.
- Tarjetas: gasto neto del período, gasto del último mes, variación contra el mes anterior y cantidad de facturas.
- Columnas apiladas: gasto por mes, repartido por rubro.
- Barras: gasto por rubro en todo el período.
- Matriz: rubro por mes, con gasto y variación.

La variación compara contra el mes calendario anterior (`EDATE`), no contra la fila anterior: si un rubro no tuvo gasto ese mes, queda vacía.

## Cómo abrirlo
1. Crear la base y el usuario de solo lectura (ver [docs/datos](../docs/datos/README.md)) y asignarle contraseña:
   `psql -U postgres -h localhost -d cuentas_a_pagar -c "\password reporte_lectura"`
2. Abrir `gasto-mensual.pbip` en Power BI Desktop.
3. Si pide credenciales: pestaña **Base de datos**, usuario `reporte_lectura`.
4. **Inicio → Actualizar**.

Para ver otra empresa: **Inicio → Transformar datos → Editar parámetros** y cambiar `EmpresaId`.

## Prueba de actualización
Se cargó una factura nueva en la base (Papelera Central, diciembre, $120.000 netos) y al apretar **Actualizar** apareció en el reporte sin ningún paso manual.
