-- Demo de actualización: carga una factura nueva de diciembre para la
-- Distribuidora del Sur. Después, en Power BI: Inicio -> Actualizar.
-- Se puede correr varias veces: si la factura ya existe, no hace nada.

INSERT INTO cxp.factura (empresa_id, proveedor_id, rubro_id, tipo, punto_venta, numero,
                         fecha_emision, fecha_vencimiento, importe_neto, importe_iva,
                         importe_otros, importe_total, estado)
VALUES (1, 2, 2, 'A', 2, 9050, '2026-12-21', '2027-01-20', 120000, 25200, 0, 145200, 'recibida')
ON CONFLICT ON CONSTRAINT uq_factura_comprobante DO NOTHING;

SELECT rubro, gasto_neto
FROM cxp.v_gasto_mensual
WHERE empresa_id = 1 AND mes = DATE '2026-12-01'
ORDER BY gasto_neto DESC;
