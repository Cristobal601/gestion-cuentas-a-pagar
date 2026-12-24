-- Usuario de mínimo privilegio para el script de conciliación (etapa 2).
-- Lee solo las columnas que usan las consultas de conciliacion/base_datos.py.
-- No puede modificar nada, ni ver usuarios, aprobaciones o importes de facturas.
--
-- Se puede correr más de una vez. Hay que volver a correrlo después de
-- 01_esquema.sql, porque ese script borra el esquema y con él los permisos.
--
-- La contraseña NO va en este archivo. Después de correrlo:
--   psql -U postgres -h localhost -d cuentas_a_pagar -c "\password conciliacion_script"

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'conciliacion_script') THEN
        CREATE ROLE conciliacion_script LOGIN;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE cuentas_a_pagar TO conciliacion_script;
GRANT USAGE   ON SCHEMA cxp TO conciliacion_script;

GRANT SELECT (id, cuit, razon_social)
    ON cxp.empresa TO conciliacion_script;
GRANT SELECT (id, empresa_id, banco, cbu, alias, moneda)
    ON cxp.cuenta_bancaria TO conciliacion_script;
GRANT SELECT (id, empresa_id, cuenta_bancaria_id, fecha, importe, medio, referencia)
    ON cxp.pago TO conciliacion_script;
GRANT SELECT (empresa_id, pago_id, factura_id)
    ON cxp.pago_aplicacion TO conciliacion_script;
GRANT SELECT (id, empresa_id, proveedor_id)
    ON cxp.factura TO conciliacion_script;
GRANT SELECT (id, empresa_id, cuit, razon_social)
    ON cxp.proveedor TO conciliacion_script;
