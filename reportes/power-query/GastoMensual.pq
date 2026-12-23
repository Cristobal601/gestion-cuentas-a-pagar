// Gasto mensual por rubro de una empresa, desde la vista cxp.v_gasto_mensual.
// El filtro por empresa se traduce a un WHERE en PostgreSQL (plegado de consultas),
// así que solo viajan los datos de la empresa elegida.
let
    Origen    = PostgreSQL.Database("localhost", "cuentas_a_pagar"),
    Vista     = Origen{[Schema = "cxp", Item = "v_gasto_mensual"]}[Data],
    Empresa   = Table.SelectRows(Vista, each [empresa_id] = EmpresaId),
    Columnas  = Table.SelectColumns(Empresa, {"empresa", "mes", "rubro", "facturas", "gasto_neto", "impuestos", "total_facturado"}),
    Tipos     = Table.TransformColumnTypes(Columnas, {
                    {"mes", type date},
                    {"facturas", Int64.Type},
                    {"gasto_neto", Currency.Type},
                    {"impuestos", Currency.Type},
                    {"total_facturado", Currency.Type}
                }),
    Ordenada  = Table.Sort(Tipos, {{"mes", Order.Ascending}, {"gasto_neto", Order.Descending}})
in
    Ordenada
