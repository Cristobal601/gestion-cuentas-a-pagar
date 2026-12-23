-- Deja la base como antes de la demo: borra la factura de cargar_factura_demo.sql.

DELETE FROM cxp.factura
WHERE empresa_id = 1 AND proveedor_id = 2 AND tipo = 'A' AND punto_venta = 2 AND numero = 9050;
