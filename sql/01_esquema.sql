-- Esquema multiempresa de cuentas a pagar (PostgreSQL 15+)
--
-- Regla: cada tabla lleva empresa_id. Las claves foráneas son compuestas
-- (empresa_id, id), así la base impide que una factura de una empresa apunte
-- a un proveedor, rubro o pago de otra.

DROP SCHEMA IF EXISTS cxp CASCADE;
CREATE SCHEMA cxp;
SET search_path TO cxp;

-- Empresa: es el "inquilino" del sistema. Su configuración vive acá.
CREATE TABLE empresa (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cuit                char(11)      NOT NULL UNIQUE CHECK (cuit ~ '^[0-9]{11}$'),
    razon_social        text          NOT NULL,
    condicion_iva       text          NOT NULL CHECK (condicion_iva IN ('responsable_inscripto', 'monotributo', 'exento')),
    limite_aprobacion   numeric(15,2) NOT NULL CHECK (limite_aprobacion >= 0),
    creado_en           timestamptz   NOT NULL DEFAULT now()
);

CREATE TABLE usuario (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id  bigint NOT NULL REFERENCES empresa (id),
    nombre      text   NOT NULL,
    email       text   NOT NULL,
    rol         text   NOT NULL CHECK (rol IN ('carga', 'aprueba', 'consulta')),
    activo      boolean NOT NULL DEFAULT true,
    UNIQUE (empresa_id, email),
    UNIQUE (empresa_id, id)
);

CREATE TABLE proveedor (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id      bigint   NOT NULL REFERENCES empresa (id),
    cuit            char(11) NOT NULL CHECK (cuit ~ '^[0-9]{11}$'),
    razon_social    text     NOT NULL,
    condicion_iva   text     NOT NULL CHECK (condicion_iva IN ('responsable_inscripto', 'monotributo', 'exento')),
    email           text,
    estado_arca     text     NOT NULL DEFAULT 'sin_verificar'
                    CHECK (estado_arca IN ('sin_verificar', 'activo', 'inactivo')),
    verificado_en   timestamptz,
    UNIQUE (empresa_id, cuit),   -- el mismo proveedor puede existir en dos empresas, una vez en cada una
    UNIQUE (empresa_id, id)
);

-- Rubros de gasto: configuración por empresa, no código.
CREATE TABLE rubro (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id  bigint NOT NULL REFERENCES empresa (id),
    nombre      text   NOT NULL,
    UNIQUE (empresa_id, nombre),
    UNIQUE (empresa_id, id)
);

CREATE TABLE cuenta_bancaria (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id  bigint  NOT NULL REFERENCES empresa (id),
    banco       text    NOT NULL,
    cbu         char(22) CHECK (cbu ~ '^[0-9]{22}$'),
    alias       text,
    moneda      char(3) NOT NULL DEFAULT 'ARS',
    UNIQUE (empresa_id, id)
);

CREATE TABLE factura (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id          bigint        NOT NULL REFERENCES empresa (id),
    proveedor_id        bigint        NOT NULL,
    rubro_id            bigint,
    tipo                char(1)       NOT NULL CHECK (tipo IN ('A', 'B', 'C', 'M')),
    punto_venta         integer       NOT NULL CHECK (punto_venta BETWEEN 1 AND 99999),
    numero              bigint        NOT NULL CHECK (numero BETWEEN 1 AND 99999999),
    fecha_emision       date          NOT NULL,
    fecha_vencimiento   date          NOT NULL,
    importe_neto        numeric(15,2) NOT NULL CHECK (importe_neto >= 0),
    importe_iva         numeric(15,2) NOT NULL DEFAULT 0 CHECK (importe_iva >= 0),
    importe_otros       numeric(15,2) NOT NULL DEFAULT 0 CHECK (importe_otros >= 0),  -- percepciones e impuestos internos
    importe_total       numeric(15,2) NOT NULL,
    moneda              char(3)       NOT NULL DEFAULT 'ARS',
    estado              text          NOT NULL DEFAULT 'recibida'
                        CHECK (estado IN ('recibida', 'rechazada', 'pendiente_aprobacion', 'aprobada', 'pagada')),
    motivo_rechazo      text,
    archivo_pdf         text,
    creado_en           timestamptz   NOT NULL DEFAULT now(),
    FOREIGN KEY (empresa_id, proveedor_id) REFERENCES proveedor (empresa_id, id),
    FOREIGN KEY (empresa_id, rubro_id)     REFERENCES rubro (empresa_id, id),
    -- Meta "0 facturas duplicadas": la base rechaza la misma factura dos veces.
    CONSTRAINT uq_factura_comprobante UNIQUE (empresa_id, proveedor_id, tipo, punto_venta, numero),
    UNIQUE (empresa_id, id),
    CONSTRAINT ck_factura_total_suma          CHECK (importe_total = importe_neto + importe_iva + importe_otros),
    CONSTRAINT ck_factura_vencimiento         CHECK (fecha_vencimiento >= fecha_emision),
    CONSTRAINT ck_factura_rechazo_con_motivo  CHECK (estado <> 'rechazada' OR motivo_rechazo IS NOT NULL)
);

CREATE TABLE aprobacion (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id  bigint      NOT NULL REFERENCES empresa (id),
    factura_id  bigint      NOT NULL,
    usuario_id  bigint      NOT NULL,
    decision    text        NOT NULL CHECK (decision IN ('aprobada', 'rechazada')),
    comentario  text,
    fecha       timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (empresa_id, factura_id) REFERENCES factura (empresa_id, id),
    FOREIGN KEY (empresa_id, usuario_id) REFERENCES usuario (empresa_id, id)
);

-- Un pago (una transferencia) puede cancelar varias facturas, y una factura
-- puede pagarse en partes. Por eso el pago se separa de su aplicación.
CREATE TABLE pago (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id          bigint        NOT NULL REFERENCES empresa (id),
    cuenta_bancaria_id  bigint        NOT NULL,
    fecha               date          NOT NULL,
    importe             numeric(15,2) NOT NULL CHECK (importe > 0),
    medio               text          NOT NULL CHECK (medio IN ('transferencia', 'echeq', 'cheque', 'efectivo')),
    referencia          text,
    FOREIGN KEY (empresa_id, cuenta_bancaria_id) REFERENCES cuenta_bancaria (empresa_id, id),
    UNIQUE (empresa_id, id)
);

CREATE TABLE pago_aplicacion (
    empresa_id  bigint        NOT NULL REFERENCES empresa (id),
    pago_id     bigint        NOT NULL,
    factura_id  bigint        NOT NULL,
    importe     numeric(15,2) NOT NULL CHECK (importe > 0),
    PRIMARY KEY (empresa_id, pago_id, factura_id),
    FOREIGN KEY (empresa_id, pago_id)    REFERENCES pago (empresa_id, id),
    FOREIGN KEY (empresa_id, factura_id) REFERENCES factura (empresa_id, id)
);

-- Extracto bancario importado. Débitos en negativo, créditos en positivo.
-- pago_id se completa al conciliar (etapa 2).
CREATE TABLE movimiento_bancario (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empresa_id          bigint        NOT NULL REFERENCES empresa (id),
    cuenta_bancaria_id  bigint        NOT NULL,
    fecha               date          NOT NULL,
    descripcion         text          NOT NULL,
    importe             numeric(15,2) NOT NULL CHECK (importe <> 0),
    referencia          text,
    pago_id             bigint,
    importado_en        timestamptz   NOT NULL DEFAULT now(),
    FOREIGN KEY (empresa_id, cuenta_bancaria_id) REFERENCES cuenta_bancaria (empresa_id, id),
    FOREIGN KEY (empresa_id, pago_id)            REFERENCES pago (empresa_id, id),
    UNIQUE (empresa_id, pago_id)   -- un pago se concilia con un solo movimiento
);

-- Índices para las consultas frecuentes, siempre encabezados por empresa_id.
CREATE INDEX ix_factura_emision     ON factura (empresa_id, fecha_emision);
CREATE INDEX ix_factura_vencimiento ON factura (empresa_id, estado, fecha_vencimiento);
CREATE INDEX ix_movimiento_fecha    ON movimiento_bancario (empresa_id, cuenta_bancaria_id, fecha);
CREATE INDEX ix_aplicacion_factura  ON pago_aplicacion (empresa_id, factura_id);
