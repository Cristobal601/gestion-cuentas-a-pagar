-- Usuario de solo lectura para Power Query y Power BI.
-- Solo puede leer las vistas de reporte, no las tablas: si alguien
-- obtiene su contraseña, no puede modificar ni ver datos fuera del reporte.
--
-- La contraseña NO va en este archivo. Después de correrlo:
--   psql -U postgres -h localhost -d cuentas_a_pagar -c "\password reporte_lectura"

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'reporte_lectura') THEN
        CREATE ROLE reporte_lectura LOGIN;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE cuentas_a_pagar TO reporte_lectura;
GRANT USAGE   ON SCHEMA cxp TO reporte_lectura;
GRANT SELECT  ON cxp.v_gasto_mensual TO reporte_lectura;
