-- =====================================================================
-- 04_datos_prueba.sql - Datos simulados de TechAssembly S.A.
-- Autor: Diego (INFERNUSRT23) - 182735
-- ---------------------------------------------------------------------
-- * BP-C-001 reproduce la prueba funcional BP-01 documentada en
--   Business-Partners/PruebaFuncional179019.md (límite $10,000, saldo $8,500).
-- * Artículos de cómputo alineados con BOM (PC001: CPU, RAM, SSD, etc.).
-- * Las fechas son relativas a CURRENT_DATE para que las vistas de riesgo
--   den el mismo resultado sin importar el día en que se ejecute.
-- =====================================================================
SET search_path TO bp, public;

-- Catálogos ------------------------------------------------------------
INSERT INTO bp.currencies VALUES
    ('MXN', 'Peso mexicano', TRUE),
    ('USD', 'Dólar estadounidense', FALSE);

INSERT INTO bp.exchange_rates VALUES
    ('USD', CURRENT_DATE - 1, 18.250000),
    ('USD', CURRENT_DATE,     18.310000);

INSERT INTO bp.payment_terms VALUES
    ('CONTADO', 'Pago de contado', 0),
    ('NET30',   'Crédito 30 días', 30),
    ('NET45',   'Crédito 45 días', 45),
    ('NET60',   'Crédito 60 días', 60);

INSERT INTO bp.partner_groups VALUES
    (100, 'Proveedores de hardware',     'V'),
    (101, 'Proveedores extranjeros',     'V'),
    (200, 'Distribuidores nacionales',   'C'),
    (201, 'Instituciones educativas',    'C'),
    (300, 'Prospectos empresariales',    'L');

-- Socios de negocio ----------------------------------------------------
INSERT INTO bp.business_partners
    (card_code, card_name, commercial_name, card_type, group_code, tax_id,
     currency_code, terms_code, credit_limit, account_balance, valid_from, website)
VALUES
    ('BP-V-001', 'Delta Componentes S.A. de C.V.', 'Delta Componentes', 'V', 100, 'DCO950101AB1', 'MXN', 'NET45', 0, 0, '2025-01-01', 'https://delta.example.mx'),
    ('BP-V-002', 'Memorias del Bajío S.A. de C.V.', 'MemoBajío',        'V', 100, 'MBA010203XY2', 'MXN', 'NET30', 0, 0, '2025-01-01', NULL),
    ('BP-V-003', 'Almacenamiento Norte S.A. de C.V.', 'AlmaNorte',      'V', 100, 'ANO120304QW3', 'MXN', 'NET30', 0, 0, '2025-01-01', NULL),
    ('BP-V-004', 'Global Storage Inc.', 'GlobalStorage',                'V', 101, 'XEXX010101000', 'USD', 'NET60', 0, 0, '2025-01-01', 'https://globalstorage.example.com'),
    ('BP-C-001', 'Distribuidora Potosina de Cómputo S.A. de C.V.', 'DiPoCom', 'C', 200, 'DPC000101AA1', 'MXN', 'NET30', 10000.00, 8500.00, '2025-01-01', NULL),
    ('BP-C-002', 'Colegio Tecnológico de San Luis A.C.', 'CTSL',        'C', 201, 'CTS990505BB2', 'MXN', 'NET45', 500000.00, 120000.00, '2025-01-01', NULL),
    ('BP-C-003', 'Comercializadora Huasteca S.A. de C.V.', 'Huasteca',  'C', 200, 'CHU101010CC3', 'MXN', 'NET30', 50000.00, 0, '2025-01-01', NULL),
    ('BP-L-001', 'Norte Digital S.A. de C.V.', 'Norte Digital',         'L', 300, 'NDI180808EE5', 'MXN', 'CONTADO', 0, 0, '2025-01-01', NULL);

-- Cliente bloqueado para ventas desde su alta
INSERT INTO bp.business_partners
    (card_code, card_name, card_type, group_code, tax_id, currency_code, terms_code,
     credit_limit, account_balance, blocked_sales, block_reason, valid_from)
VALUES
    ('BP-C-004', 'Retail Digital del Norte S.A. de C.V.', 'C', 200, 'RDN150615DD4', 'MXN', 'NET30',
     80000.00, 95000.00, TRUE, 'Facturas vencidas a más de 90 días', '2025-01-01');

-- Direcciones -----------------------------------------------------------
INSERT INTO bp.partner_addresses (card_code, address_type, street, city, state, postal_code, country, is_default) VALUES
    ('BP-V-001', 'BILL_TO', 'Av. Industrias 1200',                 'San Luis Potosí', 'SLP', '78395', 'MX', TRUE),
    ('BP-V-004', 'BILL_TO', '400 Tech Park Blvd',                  'Austin',          'TX',  '78701', 'US', TRUE),
    ('BP-C-001', 'BILL_TO', 'Av. Carranza 845',                    'San Luis Potosí', 'SLP', '78230', 'MX', TRUE),
    ('BP-C-001', 'SHIP_TO', 'Bodega Norte, Eje 128 #55',           'San Luis Potosí', 'SLP', '78395', 'MX', TRUE),
    ('BP-C-002', 'BILL_TO', 'Blvd. Salvador Nava 2010',            'San Luis Potosí', 'SLP', '78290', 'MX', TRUE),
    ('BP-C-002', 'SHIP_TO', 'Campus Oriente, Almacén de TI',       'San Luis Potosí', 'SLP', '78216', 'MX', TRUE),
    ('BP-C-002', 'SHIP_TO', 'Campus Poniente, Laboratorio 3',      'San Luis Potosí', 'SLP', '78210', 'MX', FALSE),
    ('BP-C-003', 'SHIP_TO', 'Calle Hidalgo 12',                    'Ciudad Valles',   'SLP', '79000', 'MX', TRUE),
    ('BP-C-004', 'SHIP_TO', 'Av. Constitución 300',                'Monterrey',       'NL',  '64000', 'MX', TRUE),
    ('BP-L-001', 'BILL_TO', 'Av. Venustiano Carranza 1500',        'San Luis Potosí', 'SLP', '78250', 'MX', TRUE),
    ('BP-L-001', 'SHIP_TO', 'Parque Logístico Norte, Nave 4',      'San Luis Potosí', 'SLP', '78395', 'MX', TRUE);

-- Contactos -------------------------------------------------------------
INSERT INTO bp.partner_contacts (card_code, full_name, position, department, email, phone, is_primary) VALUES
    ('BP-V-001', 'Ingrid Garza',     'Key Account Manager', 'Ventas',   'igarza@delta.example.mx',        '+52 444 987 6543', TRUE),
    ('BP-V-002', 'Óscar Medina',     'Ejecutivo de cuenta', 'Ventas',   'omedina@memobajio.example.mx',   '+52 477 123 4567', TRUE),
    ('BP-V-003', 'Laura Treviño',    'Calidad',             'Calidad',  'ltrevino@almanorte.example.mx',  '+52 818 555 0101', TRUE),
    ('BP-V-004', 'John Carter',      'Sales Rep',           'Sales',    'jcarter@globalstorage.example.com', '+1 512 555 0199', TRUE),
    ('BP-C-001', 'Ramón Ortiz',      'Compras',             'Compras',  'rortiz@dipocom.example.mx',      '+52 444 222 3344', TRUE),
    ('BP-C-002', 'Mtra. Elena Ruiz', 'Coordinadora de TI',  'TI',       'eruiz@ctsl.example.edu.mx',      '+52 444 812 0000', TRUE),
    ('BP-L-001', 'Patricia Luna',    'Directora de Compras','Compras',  'pluna@nortedigital.example.mx',  '+52 444 700 1122', TRUE);

-- Reglas de compra por proveedor/artículo (rediseño de supplier_rules) ---
INSERT INTO bp.supplier_item_rules
    (card_code, item_code, is_preferred, lead_time_days, moq, order_multiple, unit_price, currency_code, agreement_ref, requires_coa)
VALUES
    ('BP-V-001', 'CPU-RYZEN7', TRUE,  14, 10,  5, 4200.00, 'MXN', 'AM-DELTA-2026', TRUE),
    ('BP-V-001', 'RAM-16DDR5', TRUE,   7, 20, 10,  900.00, 'MXN', 'AM-DELTA-2026', TRUE),
    ('BP-V-001', 'MB-B650',    TRUE,  10,  5,  5, 2800.00, 'MXN', 'AM-DELTA-2026', TRUE),
    ('BP-V-002', 'CPU-RYZEN7', FALSE, 21,  5,  1, 4350.00, 'MXN', NULL,            TRUE),
    ('BP-V-002', 'RAM-16DDR5', FALSE,  5, 50, 25,  870.00, 'MXN', NULL,            TRUE),
    ('BP-V-002', 'PSU-650W',   TRUE,  12,  1, 50, 1100.00, 'MXN', 'AM-MEMO-2026',  FALSE),
    ('BP-V-003', 'SSD-1TB',    TRUE,  10, 10, 10, 1300.00, 'MXN', 'AM-ALMA-2026',  TRUE),
    ('BP-V-004', 'SSD-1TB',    FALSE, 25, 50, 50,   68.00, 'USD', 'GS-FRAME-26',   TRUE);

-- Historial de órdenes de compra (para el scorecard de proveedores) ----
INSERT INTO bp.purchase_orders
    (card_code, item_code, quantity, order_date, planned_release_date, expected_delivery, received_date, po_status)
VALUES
    ('BP-V-001', 'CPU-RYZEN7', 20, CURRENT_DATE - 120, CURRENT_DATE - 120, CURRENT_DATE - 106, CURRENT_DATE - 107, 'RECEIVED'),
    ('BP-V-001', 'RAM-16DDR5', 40, CURRENT_DATE - 100, CURRENT_DATE - 100, CURRENT_DATE -  93, CURRENT_DATE -  93, 'RECEIVED'),
    ('BP-V-001', 'CPU-RYZEN7', 15, CURRENT_DATE -  70, CURRENT_DATE -  70, CURRENT_DATE -  56, CURRENT_DATE -  52, 'RECEIVED'),
    ('BP-V-001', 'MB-B650',    10, CURRENT_DATE -  45, CURRENT_DATE -  45, CURRENT_DATE -  35, CURRENT_DATE -  36, 'RECEIVED'),
    ('BP-V-002', 'CPU-RYZEN7',  8, CURRENT_DATE - 110, CURRENT_DATE - 110, CURRENT_DATE -  89, CURRENT_DATE -  89, 'RECEIVED'),
    ('BP-V-002', 'RAM-16DDR5', 50, CURRENT_DATE -  80, CURRENT_DATE -  80, CURRENT_DATE -  75, CURRENT_DATE -  70, 'RECEIVED'),
    ('BP-V-002', 'PSU-650W',  100, CURRENT_DATE -  60, CURRENT_DATE -  60, CURRENT_DATE -  48, CURRENT_DATE -  41, 'RECEIVED'),
    ('BP-V-003', 'SSD-1TB',    30, CURRENT_DATE -  90, CURRENT_DATE -  90, CURRENT_DATE -  80, CURRENT_DATE -  80, 'RECEIVED'),
    ('BP-V-003', 'SSD-1TB',    20, CURRENT_DATE -  50, CURRENT_DATE -  50, CURRENT_DATE -  40, CURRENT_DATE -  41, 'RECEIVED'),
    ('BP-V-004', 'SSD-1TB',   100, CURRENT_DATE -  65, CURRENT_DATE -  65, CURRENT_DATE -  40, CURRENT_DATE -  40, 'RECEIVED');

-- Orden de compra abierta
INSERT INTO bp.purchase_orders (card_code, item_code, quantity, planned_release_date)
VALUES ('BP-V-001', 'RAM-16DDR5', 30, CURRENT_DATE);

-- Certificados de análisis (CoA) ----------------------------------------
INSERT INTO bp.supplier_certificates (card_code, item_code, lot_number, issued_at, coa_status, reviewed_by, reviewed_at, notes) VALUES
    ('BP-V-001', 'CPU-RYZEN7', 'L-CPU-001', CURRENT_DATE - 107, 'APPROVED', 'calidad.mperez', now() - INTERVAL '106 days', NULL),
    ('BP-V-001', 'RAM-16DDR5', 'L-RAM-001', CURRENT_DATE -  93, 'APPROVED', 'calidad.mperez', now() - INTERVAL '92 days',  NULL),
    ('BP-V-001', 'CPU-RYZEN7', 'L-CPU-002', CURRENT_DATE -  52, 'APPROVED', 'calidad.mperez', now() - INTERVAL '51 days',  NULL),
    ('BP-V-001', 'MB-B650',    'L-MB-001',  CURRENT_DATE -  36, 'PENDING',  NULL, NULL, 'En laboratorio'),
    ('BP-V-002', 'CPU-RYZEN7', 'L-CPU-101', CURRENT_DATE -  89, 'APPROVED', 'calidad.mperez', now() - INTERVAL '88 days',  NULL),
    ('BP-V-002', 'RAM-16DDR5', 'L-RAM-101', CURRENT_DATE -  70, 'REJECTED', 'calidad.jsosa',  now() - INTERVAL '69 days',  'Fallo de prueba térmica'),
    ('BP-V-003', 'SSD-1TB',    'L-SSD-001', CURRENT_DATE -  80, 'REJECTED', 'calidad.jsosa',  now() - INTERVAL '79 days',  'Sectores defectuosos'),
    ('BP-V-003', 'SSD-1TB',    'L-SSD-002', CURRENT_DATE -  41, 'REJECTED', 'calidad.jsosa',  now() - INTERVAL '40 days',  'Sectores defectuosos'),
    ('BP-V-004', 'SSD-1TB',    'L-SSD-901', CURRENT_DATE -  40, 'APPROVED', 'calidad.mperez', now() - INTERVAL '39 days',  NULL);

-- Bloqueo del proveedor tras dos CoA rechazados (queda en audit_log)
UPDATE bp.business_partners
   SET blocked_purchases = TRUE,
       block_reason      = 'CoA rechazado en dos lotes consecutivos'
 WHERE card_code = 'BP-V-003';

-- Especificaciones de empaque de clientes -------------------------------
INSERT INTO bp.customer_packaging_specs (card_code, item_code, packaging_type, units_per_package, labeling, tolerance_pct) VALUES
    ('BP-C-002', 'CPU-RYZEN7', 'Caja individual antiestática', 1,  'Etiqueta con número de inventario CTSL', 0),
    ('BP-C-002', 'RAM-16DDR5', 'Blíster',                      2,  NULL,                                     0),
    ('BP-C-001', 'RAM-16DDR5', 'Caja master',                  10, 'Código de barras EAN-13',                2.5);

-- Pedidos de cliente ----------------------------------------------------
-- SO-0001: ventana próxima (EN_RIESGO)
INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, order_date,
                                delivery_window_start, delivery_window_end, currency_code)
SELECT 'SO-0001', 'BP-C-002', address_id, CURRENT_DATE - 10, CURRENT_DATE + 2, CURRENT_DATE + 5, 'MXN'
FROM bp.partner_addresses WHERE card_code = 'BP-C-002' AND address_type = 'SHIP_TO' AND is_default;
INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price) VALUES
    ('SO-0001', 1, 'CPU-RYZEN7', 20, 6500.00),
    ('SO-0001', 2, 'RAM-16DDR5', 40, 1500.00);

-- SO-0002: ventana lejana (A_TIEMPO)
INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, order_date,
                                delivery_window_start, delivery_window_end, currency_code)
SELECT 'SO-0002', 'BP-C-002', address_id, CURRENT_DATE, CURRENT_DATE + 25, CURRENT_DATE + 30, 'MXN'
FROM bp.partner_addresses WHERE card_code = 'BP-C-002' AND street LIKE 'Campus Poniente%';
INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price) VALUES
    ('SO-0002', 1, 'SSD-1TB', 30, 2100.00);

-- SO-0003: ventana vencida y aún en producción (VENCIDO)
INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, order_date,
                                delivery_window_start, delivery_window_end, currency_code)
SELECT 'SO-0003', 'BP-C-002', address_id, CURRENT_DATE - 20, CURRENT_DATE - 10, CURRENT_DATE - 3, 'MXN'
FROM bp.partner_addresses WHERE card_code = 'BP-C-002' AND address_type = 'SHIP_TO' AND is_default;
INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price) VALUES
    ('SO-0003', 1, 'PSU-650W', 25, 1900.00);
UPDATE bp.customer_orders SET order_status = 'IN_PRODUCTION' WHERE customer_order_id = 'SO-0003';

-- SO-0004: pedido histórico entregado de un cliente que después se inactivó
INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, order_date,
                                delivery_window_start, delivery_window_end, currency_code)
SELECT 'SO-0004', 'BP-C-003', address_id, CURRENT_DATE - 200, CURRENT_DATE - 190, CURRENT_DATE - 185, 'MXN'
FROM bp.partner_addresses WHERE card_code = 'BP-C-003';
INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price) VALUES
    ('SO-0004', 1, 'MB-B650', 10, 3900.00);
UPDATE bp.customer_orders SET order_status = 'DELIVERED' WHERE customer_order_id = 'SO-0004';

UPDATE bp.business_partners SET status = 'INACTIVE' WHERE card_code = 'BP-C-003';

-- Bitácora inicial de decisiones (como lo haría el agente)
SELECT * FROM bp.fn_attempt_document('BP-V-003', 'PURCHASE_ORDER', 13000, 'MXN');
SELECT * FROM bp.fn_attempt_document('BP-C-004', 'SALES_ORDER', 5000, 'MXN');
SELECT * FROM bp.fn_attempt_document('BP-C-002', 'SALES_ORDER', 25000, 'MXN');
