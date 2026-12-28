-- Validación de CUIT (etapa 2): la base rechaza dígitos verificadores incorrectos
-- y se crea el usuario que guarda el resultado de ARCA.
--
-- Se puede correr más de una vez. Hay que volver a correrlo después de 01_esquema.sql.
-- Si ya hay CUIT inválidos cargados, falla y no cambia nada: primero hay que corregirlos.
--
-- La contraseña NO va en este archivo. Después de correrlo:
--   psql -U postgres -h localhost -d cuentas_a_pagar -c "\password validacion_cuit"

BEGIN;

-- Mismo cálculo que arca/cuit.py. Si la cuenta da 10, ningún dígito es válido.
CREATE OR REPLACE FUNCTION cxp.cuit_valido(cuit text) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT
AS $$
    SELECT CASE WHEN cuit ~ '^[0-9]{11}$' THEN
        (11 - (SELECT sum(substr(cuit, n, 1)::int * substr('5432765432', n, 1)::int)
               FROM generate_series(1, 10) AS n) % 11) % 11 = substr(cuit, 11, 1)::int
    ELSE false END
$$;

ALTER TABLE cxp.empresa   DROP CONSTRAINT IF EXISTS ck_empresa_cuit_digito;
ALTER TABLE cxp.empresa   ADD  CONSTRAINT ck_empresa_cuit_digito   CHECK (cxp.cuit_valido(cuit));
ALTER TABLE cxp.proveedor DROP CONSTRAINT IF EXISTS ck_proveedor_cuit_digito;
ALTER TABLE cxp.proveedor ADD  CONSTRAINT ck_proveedor_cuit_digito CHECK (cxp.cuit_valido(cuit));

-- ARCA también puede contestar que el CUIT no existe: no es lo mismo que inactivo.
ALTER TABLE cxp.proveedor DROP CONSTRAINT IF EXISTS proveedor_estado_arca_check;
ALTER TABLE cxp.proveedor ADD  CONSTRAINT proveedor_estado_arca_check
    CHECK (estado_arca IN ('sin_verificar', 'activo', 'inactivo', 'no_encontrado'));

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'validacion_cuit') THEN
        CREATE ROLE validacion_cuit LOGIN;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE cuentas_a_pagar TO validacion_cuit;
GRANT USAGE   ON SCHEMA cxp TO validacion_cuit;
GRANT SELECT (id, razon_social)
    ON cxp.empresa TO validacion_cuit;
GRANT SELECT (id, empresa_id, cuit, razon_social, estado_arca)
    ON cxp.proveedor TO validacion_cuit;
GRANT UPDATE (estado_arca, verificado_en)
    ON cxp.proveedor TO validacion_cuit;

COMMIT;
