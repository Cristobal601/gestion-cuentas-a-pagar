-- Vista del reporte mensual de gastos. Es la fuente que consume Power Query.
--
-- Criterio: gasto devengado por fecha de emisión, sin facturas rechazadas.
-- El gasto es el importe neto: para un responsable inscripto el IVA y las
-- percepciones son crédito fiscal, no gasto.

SET search_path TO cxp;

CREATE OR REPLACE VIEW v_gasto_mensual AS
SELECT
    f.empresa_id,
    e.razon_social                              AS empresa,
    date_trunc('month', f.fecha_emision)::date  AS mes,
    coalesce(r.nombre, 'Sin rubro')             AS rubro,
    count(*)                                    AS facturas,
    sum(f.importe_neto)                         AS gasto_neto,
    sum(f.importe_iva + f.importe_otros)        AS impuestos,
    sum(f.importe_total)                        AS total_facturado
FROM factura f
JOIN empresa e    ON e.id = f.empresa_id
LEFT JOIN rubro r ON r.empresa_id = f.empresa_id AND r.id = f.rubro_id
WHERE f.estado <> 'rechazada'
GROUP BY f.empresa_id, e.razon_social, date_trunc('month', f.fecha_emision), coalesce(r.nombre, 'Sin rubro');

-- Ejemplos de consultas. Todas filtran por empresa_id.

-- 1. Gasto del mes por rubro, con participación y variación contra el mes anterior.
SELECT
    mes,
    rubro,
    gasto_neto,
    round(100 * gasto_neto / sum(gasto_neto) OVER (PARTITION BY mes), 1)          AS participacion_pct,
    gasto_neto - lag(gasto_neto) OVER (PARTITION BY rubro ORDER BY mes)           AS variacion_vs_mes_anterior
FROM v_gasto_mensual
WHERE empresa_id = 1
ORDER BY mes, gasto_neto DESC;

-- 2. Deuda pendiente con proveedores: total facturado menos lo aplicado en pagos.
SELECT
    p.razon_social,
    f.tipo || ' ' || lpad(f.punto_venta::text, 5, '0') || '-' || lpad(f.numero::text, 8, '0') AS comprobante,
    f.fecha_vencimiento,
    f.importe_total - coalesce(sum(pa.importe), 0)                                   AS saldo,
    CASE WHEN f.fecha_vencimiento < DATE '2026-12-22' THEN 'vencida' ELSE 'a vencer' END AS situacion
FROM factura f
JOIN proveedor p ON p.empresa_id = f.empresa_id AND p.id = f.proveedor_id
LEFT JOIN pago_aplicacion pa ON pa.empresa_id = f.empresa_id AND pa.factura_id = f.id
WHERE f.empresa_id = 2
  AND f.estado <> 'rechazada'
GROUP BY p.razon_social, f.id
HAVING f.importe_total - coalesce(sum(pa.importe), 0) > 0
ORDER BY f.fecha_vencimiento;
