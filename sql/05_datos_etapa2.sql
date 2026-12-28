-- Datos extra para probar la conciliación de la etapa 2. Correr después de 02_datos_prueba.sql.
-- Se puede correr más de una vez: si los pagos ya existen, no los duplica.
--
-- Suma dos pagos de diciembre que generan casos para revisar:
--   * Distribuidora del Sur: pago OP-0004 registrado el 21/12 que todavía no aparece en el extracto.
--   * Estudio Contable Norte: pago OP-0005 cargado por $203.000 cuando el banco debitó $230.000
--     (error de tipeo al registrarlo).

SET search_path TO cxp;

WITH nuevo AS (
    INSERT INTO pago (empresa_id, cuenta_bancaria_id, fecha, importe, medio, referencia)
    SELECT 1, 1, DATE '2026-12-21', 508200, 'transferencia', 'OP-0004'
    WHERE NOT EXISTS (SELECT 1 FROM pago WHERE empresa_id = 1 AND referencia = 'OP-0004')
    RETURNING empresa_id, id
)
INSERT INTO pago_aplicacion (empresa_id, pago_id, factura_id, importe)
SELECT empresa_id, id, 5, 508200 FROM nuevo;

UPDATE factura SET estado = 'pagada' WHERE empresa_id = 1 AND id = 5;

WITH nuevo AS (
    INSERT INTO pago (empresa_id, cuenta_bancaria_id, fecha, importe, medio, referencia)
    SELECT 2, 2, DATE '2026-12-10', 203000, 'transferencia', 'OP-0005'
    WHERE NOT EXISTS (SELECT 1 FROM pago WHERE empresa_id = 2 AND referencia = 'OP-0005')
    RETURNING empresa_id, id
)
INSERT INTO pago_aplicacion (empresa_id, pago_id, factura_id, importe)
SELECT empresa_id, id, 18, 203000 FROM nuevo;
