-- Datos de prueba: dos empresas ficticias, octubre a diciembre de 2026.
-- CUITs inventados con dígito verificador válido. Correr después de 01_esquema.sql.

SET search_path TO cxp;

INSERT INTO empresa (id, cuit, razon_social, condicion_iva, limite_aprobacion) OVERRIDING SYSTEM VALUE VALUES
    (1, '30712345671', 'Distribuidora del Sur SA',   'responsable_inscripto', 500000),
    (2, '30718765435', 'Estudio Contable Norte SRL', 'responsable_inscripto', 150000);

INSERT INTO usuario (id, empresa_id, nombre, email, rol) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 'Marta Gómez',  'marta@distribuidora.example',  'carga'),
    (2, 1, 'Ricardo Sur',  'ricardo@distribuidora.example','aprueba'),
    (3, 2, 'Sofía Díaz',   'sofia@estudionorte.example',   'carga'),
    (4, 2, 'Héctor Norte', 'hector@estudionorte.example',  'aprueba');

-- Energía Pampeana aparece en las dos empresas: mismo CUIT, dos registros separados.
INSERT INTO proveedor (id, empresa_id, cuit, razon_social, condicion_iva, estado_arca) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, '30701112225', 'Transportes Ruta 3 SA',          'responsable_inscripto', 'activo'),
    (2, 1, '30703334446', 'Papelera Central SRL',           'responsable_inscripto', 'activo'),
    (3, 1, '30705556667', 'Energía Pampeana SA',            'responsable_inscripto', 'activo'),
    (4, 1, '20281234561', 'Pérez Juan Carlos',              'monotributo',           'sin_verificar'),
    (5, 2, '27319876540', 'García Laura',                   'monotributo',           'activo'),
    (6, 2, '30707778888', 'Inmobiliaria Plaza SA',          'responsable_inscripto', 'activo'),
    (7, 2, '30705556667', 'Energía Pampeana SA',            'responsable_inscripto', 'activo'),
    (8, 2, '30709990000', 'Conectar Telecomunicaciones SA', 'responsable_inscripto', 'activo');

INSERT INTO rubro (id, empresa_id, nombre) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 'Fletes'),
    (2, 1, 'Insumos de oficina'),
    (3, 1, 'Servicios'),
    (4, 1, 'Mantenimiento'),
    (5, 2, 'Honorarios'),
    (6, 2, 'Alquiler'),
    (7, 2, 'Servicios'),
    (8, 2, 'Telecomunicaciones');

INSERT INTO cuenta_bancaria (id, empresa_id, banco, cbu, alias) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 'Banco de prueba A', '0110000000000000000011', 'DISTRI.SUR.PAGOS'),
    (2, 2, 'Banco de prueba B', '0070000000000000000022', 'ESTUDIO.NORTE.CTA');

INSERT INTO factura (id, empresa_id, proveedor_id, rubro_id, tipo, punto_venta, numero,
                     fecha_emision, fecha_vencimiento, importe_neto, importe_iva, importe_otros,
                     importe_total, estado, motivo_rechazo) OVERRIDING SYSTEM VALUE VALUES
    -- Distribuidora del Sur (límite de aprobación: $500.000)
    ( 1, 1, 1, 1, 'A', 3,   1501, '2026-10-05', '2026-11-04', 600000, 126000,    0, 726000, 'pagada',    NULL),
    ( 2, 1, 2, 2, 'A', 2,   8801, '2026-10-12', '2026-11-11',  85000,  17850,    0, 102850, 'pagada',    NULL),
    ( 3, 1, 3, 3, 'A', 5, 120045, '2026-10-20', '2026-11-05', 140000,  37800, 4200, 182000, 'pagada',    NULL),
    ( 4, 1, 4, 4, 'C', 1,     45, '2026-10-28', '2026-11-10',  95000,      0,    0,  95000, 'pagada',    NULL),
    ( 5, 1, 1, 1, 'A', 3,   1544, '2026-11-06', '2026-12-06', 420000,  88200,    0, 508200, 'aprobada',  NULL),
    ( 6, 1, 2, 2, 'A', 2,   8902, '2026-11-15', '2026-12-15',  60000,  12600,    0,  72600, 'pagada',    NULL),
    ( 7, 1, 3, 3, 'A', 5, 121310, '2026-11-20', '2026-12-05', 150000,  40500, 4500, 195000, 'pagada',    NULL),
    ( 8, 1, 1, 1, 'A', 3,   1590, '2026-12-04', '2027-01-03', 380000,  79800,    0, 459800, 'recibida',  NULL),
    ( 9, 1, 4, 4, 'C', 1,     52, '2026-12-10', '2026-12-24',  70000,      0,    0,  70000, 'rechazada', 'El importe no coincide con el presupuesto'),
    (10, 1, 3, 3, 'A', 5, 122600, '2026-12-18', '2027-01-05', 155000,  41850, 4650, 201500, 'recibida',  NULL),
    -- Estudio Contable Norte (límite de aprobación: $150.000)
    (11, 2, 5, 5, 'C', 2,    310, '2026-10-01', '2026-10-10', 230000,      0,    0, 230000, 'pagada',    NULL),
    (12, 2, 6, 6, 'A', 1,   2210, '2026-10-01', '2026-10-10', 800000, 168000,    0, 968000, 'pagada',    NULL),
    (13, 2, 7, 7, 'A', 5, 120990, '2026-10-22', '2026-11-08',  45000,  12150, 1350,  58500, 'pagada',    NULL),
    (14, 2, 8, 8, 'A', 4,  77001, '2026-10-15', '2026-10-30',  30000,   6300,    0,  36300, 'pagada',    NULL),
    (15, 2, 5, 5, 'C', 2,    318, '2026-11-02', '2026-11-10', 230000,      0,    0, 230000, 'pagada',    NULL),
    (16, 2, 6, 6, 'A', 1,   2260, '2026-11-01', '2026-11-10', 800000, 168000,    0, 968000, 'pagada',    NULL),
    (17, 2, 8, 8, 'A', 4,  77950, '2026-11-15', '2026-11-30',  30000,   6300,    0,  36300, 'pagada',    NULL),
    (18, 2, 5, 5, 'C', 2,    325, '2026-12-01', '2026-12-10', 230000,      0,    0, 230000, 'aprobada',  NULL),
    (19, 2, 6, 6, 'A', 1,   2311, '2026-12-01', '2026-12-10', 800000, 168000,    0, 968000, 'pendiente_aprobacion', NULL),
    (20, 2, 8, 8, 'A', 4,  78890, '2026-12-15', '2026-12-30',  30000,   6300,    0,  36300, 'recibida',  NULL);

-- Solo las facturas que superan el límite pasan por el dueño.
INSERT INTO aprobacion (empresa_id, factura_id, usuario_id, decision, fecha) VALUES
    (1,  1, 2, 'aprobada', '2026-10-30 10:00-03'),
    (1,  5, 2, 'aprobada', '2026-12-02 09:30-03'),
    (2, 11, 4, 'aprobada', '2026-10-08 11:00-03'),
    (2, 12, 4, 'aprobada', '2026-10-08 11:05-03'),
    (2, 15, 4, 'aprobada', '2026-11-07 16:20-03'),
    (2, 16, 4, 'aprobada', '2026-11-07 16:22-03'),
    (2, 18, 4, 'aprobada', '2026-12-05 12:00-03');

-- Pagos: algunos cancelan varias facturas en una sola transferencia.
INSERT INTO pago (id, empresa_id, cuenta_bancaria_id, fecha, importe, medio, referencia) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 1, '2026-11-04',  726000, 'transferencia', 'OP-0001'),
    (2, 1, 1, '2026-11-05',  379850, 'transferencia', 'OP-0002'),
    (3, 1, 1, '2026-12-05',  267600, 'transferencia', 'OP-0003'),
    (4, 2, 2, '2026-10-09', 1198000, 'transferencia', 'OP-0001'),
    (5, 2, 2, '2026-10-30',   94800, 'transferencia', 'OP-0002'),
    (6, 2, 2, '2026-11-10', 1198000, 'transferencia', 'OP-0003'),
    (7, 2, 2, '2026-11-30',   36300, 'transferencia', 'OP-0004');

INSERT INTO pago_aplicacion (empresa_id, pago_id, factura_id, importe) VALUES
    (1, 1,  1, 726000),
    (1, 2,  2, 102850), (1, 2,  3, 182000), (1, 2,  4, 95000),
    (1, 3,  6,  72600), (1, 3,  7, 195000),
    (2, 4, 11, 230000), (2, 4, 12, 968000),
    (2, 5, 13,  58500), (2, 5, 14,  36300),
    (2, 6, 15, 230000), (2, 6, 16, 968000),
    (2, 7, 17,  36300);

-- Extracto bancario. El último movimiento de cada empresa queda sin conciliar
-- y hay gastos bancarios sin pago asociado: es el trabajo de la etapa 2.
INSERT INTO movimiento_bancario (empresa_id, cuenta_bancaria_id, fecha, descripcion, importe, pago_id) VALUES
    (1, 1, '2026-11-04', 'TRANSF. A 30701112225',             -726000.00, 1),
    (1, 1, '2026-11-05', 'TRANSF. MULTIPLE OP-0002',          -379850.00, 2),
    (1, 1, '2026-11-10', 'COMISION MANTENIMIENTO CUENTA',       -8500.00, NULL),
    (1, 1, '2026-11-15', 'ACREDITACION COBRANZA CLIENTES',    1500000.00, NULL),
    (1, 1, '2026-11-30', 'IMP. LEY 25413 S/DEBITOS',            -6635.10, NULL),
    (1, 1, '2026-12-05', 'TRANSF. MULTIPLE OP-0003',          -267600.00, NULL),
    (2, 2, '2026-10-09', 'TRANSF. MULTIPLE OP-0001',         -1198000.00, 4),
    (2, 2, '2026-10-30', 'TRANSF. MULTIPLE OP-0002',           -94800.00, 5),
    (2, 2, '2026-11-10', 'TRANSF. MULTIPLE OP-0003',         -1198000.00, 6),
    (2, 2, '2026-11-30', 'TRANSF. A 30709990000',              -36300.00, NULL);

-- Ajustar las secuencias después de insertar con id explícito.
SELECT setval(pg_get_serial_sequence('cxp.empresa', 'id'),         (SELECT max(id) FROM empresa));
SELECT setval(pg_get_serial_sequence('cxp.usuario', 'id'),         (SELECT max(id) FROM usuario));
SELECT setval(pg_get_serial_sequence('cxp.proveedor', 'id'),       (SELECT max(id) FROM proveedor));
SELECT setval(pg_get_serial_sequence('cxp.rubro', 'id'),           (SELECT max(id) FROM rubro));
SELECT setval(pg_get_serial_sequence('cxp.cuenta_bancaria', 'id'), (SELECT max(id) FROM cuenta_bancaria));
SELECT setval(pg_get_serial_sequence('cxp.factura', 'id'),         (SELECT max(id) FROM factura));
SELECT setval(pg_get_serial_sequence('cxp.pago', 'id'),            (SELECT max(id) FROM pago));
