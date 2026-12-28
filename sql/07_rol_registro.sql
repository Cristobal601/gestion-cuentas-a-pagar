-- Usuario que registra la conciliación aprobada (etapa 2).
-- Es distinto de conciliacion_script a propósito: el que propone no puede registrar.
--
-- Solo escribe en movimiento_bancario: inserta movimientos y completa pago_id.
-- No puede borrar, ni cambiar importes o fechas, ni tocar pagos o facturas.
--
-- Se puede correr más de una vez. Hay que volver a correrlo después de 01_esquema.sql.
--
-- La contraseña NO va en este archivo. Después de correrlo:
--   psql -U postgres -h localhost -d cuentas_a_pagar -c "\password conciliacion_registro"

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'conciliacion_registro') THEN
        CREATE ROLE conciliacion_registro LOGIN;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE cuentas_a_pagar TO conciliacion_registro;
GRANT USAGE   ON SCHEMA cxp TO conciliacion_registro;

GRANT SELECT (id, cuit, razon_social)
    ON cxp.empresa TO conciliacion_registro;
GRANT SELECT (id, empresa_id, banco, cbu, alias, moneda)
    ON cxp.cuenta_bancaria TO conciliacion_registro;
GRANT SELECT (id, empresa_id, cuenta_bancaria_id, importe)
    ON cxp.pago TO conciliacion_registro;

GRANT SELECT ON cxp.movimiento_bancario TO conciliacion_registro;
GRANT INSERT (empresa_id, cuenta_bancaria_id, fecha, descripcion, importe, referencia, pago_id)
    ON cxp.movimiento_bancario TO conciliacion_registro;
GRANT UPDATE (pago_id)
    ON cxp.movimiento_bancario TO conciliacion_registro;
