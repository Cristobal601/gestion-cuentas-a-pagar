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
| `gasto-mensual.pbix` | El reporte de Power BI |
| `power-query/EmpresaId.pq` | Parámetro de empresa (lenguaje M) |
| `power-query/GastoMensual.pq` | Consulta que lee la vista (lenguaje M) |

Las consultas se guardan también como texto porque el `.pbix` es binario y Git no muestra sus cambios.

## Cómo abrirlo
1. Crear la base y el usuario de solo lectura (ver [docs/datos](../docs/datos/README.md)) y asignarle contraseña:
   `psql -U postgres -h localhost -d cuentas_a_pagar -c "\password reporte_lectura"`
2. Abrir `gasto-mensual.pbix` en Power BI Desktop.
3. Si pide credenciales: pestaña **Base de datos**, usuario `reporte_lectura`.
4. **Inicio → Actualizar**.

Para ver otra empresa: **Inicio → Transformar datos → Editar parámetros** y cambiar `EmpresaId`.

## Prueba de actualización
Se cargó una factura nueva en la base (Papelera Central, diciembre, $120.000 netos) y al apretar **Actualizar** apareció en el reporte sin ningún paso manual.
