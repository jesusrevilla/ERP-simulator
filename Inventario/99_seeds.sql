-- Datos semilla para todo el modulo de inventario (secciones 1 a 9)
-- Idempotente: se puede correr mas de una vez sin duplicar catalogos
-- Matricula: 181884

SET search_path = erp, public;

-- 1. Unidades de medida
INSERT INTO erp.uom_group (name, base_uom) VALUES
    ('UNIDADES', 'PZA'),
    ('PESO',     'KG')
ON CONFLICT (name) DO NOTHING;

INSERT INTO erp.uom_conversion (uom_group_id, uom_code, factor_to_base)
SELECT g.uom_group_id, v.uom_code, v.factor
FROM erp.uom_group g
JOIN (VALUES
    ('UNIDADES', 'PZA',    1.0),
    ('UNIDADES', 'CAJA',   10.0),
    ('UNIDADES', 'TARIMA', 100.0),
    ('PESO',     'KG',     1.0),
    ('PESO',     'TON',    1000.0)
) AS v(gname, uom_code, factor) ON v.gname = g.name
ON CONFLICT (uom_group_id, uom_code) DO NOTHING;

-- 2. Articulos (cubrimos los 3 metodos de costeo, lotes, series y un caso bajo costo)
INSERT INTO erp.item (
    item_code, description, is_sales_item, is_purchase_item, is_inventory_item,
    batch_managed, serial_managed, costing_method, standard_cost, avg_cost, uom_group_id
)
SELECT
    v.code, v.descr, TRUE, TRUE, TRUE,
    v.b_man, v.s_man, v.cm::erp.costing_method, v.std_c, v.avg_c, g.uom_group_id
FROM (VALUES
    ('ART-FIFO-01', 'Taladro Inalambrico 20V',  FALSE, FALSE, 'FIFO',           0.0,   6.0, 'UNIDADES'),
    ('ART-PROM-01', 'Caja de Tornillos M6',     FALSE, FALSE, 'PROMEDIO_MOVIL', 0.0,   6.0, 'UNIDADES'),
    ('ART-STD-01',  'Guantes de Seguridad',     FALSE, FALSE, 'ESTANDAR',       45.0, 45.0, 'UNIDADES'),
    ('ART-LOTE-01', 'Resina Epoxica Industrial',TRUE,  FALSE, 'FIFO',           0.0, 120.0, 'PESO'),
    ('ART-SER-01',  'Escaner Codigo de Barras', FALSE, TRUE,  'ESTANDAR',      850.0,850.0, 'UNIDADES'),
    ('ART-PROMO-01','Cable HDMI 2m (remate)',   FALSE, FALSE, 'ESTANDAR',       80.0, 80.0, 'UNIDADES')
) AS v(code, descr, b_man, s_man, cm, std_c, avg_c, gname)
JOIN erp.uom_group g ON g.name = v.gname
ON CONFLICT (item_code) DO NOTHING;

-- 3. Almacenes y ubicaciones
INSERT INTO erp.warehouse (code, name, type) VALUES
    ('ALM-01', 'Almacen Central',  'NORMAL'),
    ('ALM-02', 'Almacen Norte',    'NORMAL'),
    ('ALM-TR', 'Almacen Transito', 'TRANSITO')
ON CONFLICT (code) DO NOTHING;

INSERT INTO erp.bin_location (warehouse_id, code)
SELECT w.warehouse_id, b.code
FROM erp.warehouse w
JOIN (VALUES
    ('ALM-01', 'PASILLO-A1'),
    ('ALM-01', 'PASILLO-B1'),
    ('ALM-02', 'RACK-01')
) AS b(wcode, code) ON b.wcode = w.code
ON CONFLICT (warehouse_id, code) DO NOTHING;

-- 4. Lotes y series de ejemplo
INSERT INTO erp.batch (item_code, batch_number, expiry_date) VALUES
    ('ART-LOTE-01', 'LOT-2026-01', CURRENT_DATE + INTERVAL '180 days'),
    ('ART-LOTE-01', 'LOT-2026-02', CURRENT_DATE + INTERVAL '365 days')
ON CONFLICT (item_code, batch_number) DO NOTHING;

INSERT INTO erp.serial_number (item_code, serial, status, warehouse_id)
SELECT 'ART-SER-01', s.sn, 'EN_STOCK', w.warehouse_id
FROM erp.warehouse w
CROSS JOIN (VALUES ('SER-2026-001'), ('SER-2026-002')) AS s(sn)
WHERE w.code = 'ALM-01'
ON CONFLICT (item_code, serial) DO NOTHING;

-- 5. Socios de negocio (clientes y proveedores)
INSERT INTO erp.business_partner (partner_code, name, is_customer, is_supplier) VALUES
    ('CLI-001', 'Ferreteria El Centro SA', TRUE,  FALSE),
    ('CLI-002', 'Constructora Potosi',     TRUE,  FALSE),
    ('PROV-01', 'Herramientas del Norte',  FALSE, TRUE),
    ('PROV-02', 'Quimicos Industriales',   FALSE, TRUE)
ON CONFLICT (partner_code) DO NOTHING;

-- 6. Cuentas contables base
INSERT INTO erp.gl_account (account_code, name) VALUES
    ('1150', 'Inventario de Mercancias'),
    ('1155', 'Inventario en Transito'),
    ('2105', 'Proveedores / GR-IR'),
    ('5100', 'Costo de Ventas')
ON CONFLICT (account_code) DO NOTHING;

-- 7. Listas de precios en cascada (Base -> Mayoreo 0.85 -> Distribuidor 0.90; Menudeo 1.20)
INSERT INTO erp.price_list (name, base_list_id, factor)
VALUES ('Lista Base', NULL, 1.0)
ON CONFLICT (name) DO NOTHING;

INSERT INTO erp.price_list (name, base_list_id, factor)
SELECT 'Lista Mayoreo', price_list_id, 0.85 FROM erp.price_list WHERE name = 'Lista Base'
ON CONFLICT (name) DO NOTHING;

INSERT INTO erp.price_list (name, base_list_id, factor)
SELECT 'Lista Menudeo', price_list_id, 1.20 FROM erp.price_list WHERE name = 'Lista Base'
ON CONFLICT (name) DO NOTHING;

INSERT INTO erp.price_list (name, base_list_id, factor)
SELECT 'Lista Distribuidor', price_list_id, 0.90 FROM erp.price_list WHERE name = 'Lista Mayoreo'
ON CONFLICT (name) DO NOTHING;

-- Precios en lista base (incluyendo ART-PROMO-01 abajo del costo de 80 para probar la alerta)
INSERT INTO erp.item_price (price_list_id, item_code, price, is_manual)
SELECT pl.price_list_id, v.item_code, v.price, FALSE
FROM erp.price_list pl
CROSS JOIN (VALUES
    ('ART-FIFO-01',  15.00),
    ('ART-PROM-01',  12.00),
    ('ART-STD-01',   75.00),
    ('ART-LOTE-01', 195.00),
    ('ART-SER-01', 1350.00),
    ('ART-PROMO-01', 65.00)
) AS v(item_code, price)
WHERE pl.name = 'Lista Base'
ON CONFLICT (price_list_id, item_code) DO NOTHING;

-- Ejemplo de precio manual en Mayoreo que no se debe pisar en la cascada
INSERT INTO erp.item_price (price_list_id, item_code, price, is_manual)
SELECT price_list_id, 'ART-STD-01', 60.00, TRUE
FROM erp.price_list WHERE name = 'Lista Mayoreo'
ON CONFLICT (price_list_id, item_code) DO NOTHING;

-- Propagamos precios desde Lista Base hacia todas las hijas
DO $$
DECLARE v_base_id INT;
BEGIN
    SELECT price_list_id INTO v_base_id FROM erp.price_list WHERE name = 'Lista Base';
    CALL erp.sp_recalc_price_list(v_base_id);
END $$;

-- 8. Grupos de descuento (uno vigente y uno vencido para probar vigencia)
INSERT INTO erp.discount_group (name, discount_pct, valid_from, valid_to) VALUES
    ('Desc Clientes Frecuentes', 10.0, CURRENT_DATE - INTERVAL '30 days', CURRENT_DATE + INTERVAL '90 days'),
    ('Promo Ferreteria',          5.0, CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE + INTERVAL '60 days'),
    ('Promo Vencida',            25.0, CURRENT_DATE - INTERVAL '90 days', CURRENT_DATE - INTERVAL '10 days')
ON CONFLICT (name) DO NOTHING;

INSERT INTO erp.discount_group_partner (discount_group_id, partner_code)
SELECT discount_group_id, 'CLI-001'
FROM erp.discount_group WHERE name = 'Desc Clientes Frecuentes'
ON CONFLICT DO NOTHING;

INSERT INTO erp.discount_group_item (discount_group_id, item_code)
SELECT discount_group_id, 'ART-FIFO-01'
FROM erp.discount_group WHERE name IN ('Promo Ferreteria', 'Promo Vencida')
ON CONFLICT DO NOTHING;

-- 9. Movimientos iniciales, stock, capas FIFO y ordenes (solo si la BD aun no tiene docs)
DO $$
DECLARE
    v_wh1    INT;
    v_pl1    INT;
    v_je1    BIGINT;
    v_doc1   BIGINT;
    v_line1  BIGINT;
    v_line2  BIGINT;
    v_line3  BIGINT;
    v_je2    BIGINT;
    v_doc2   BIGINT;
    v_po_id  BIGINT;
    v_so_id  BIGINT;
BEGIN
    IF EXISTS (SELECT 1 FROM erp.inventory_doc) THEN
        RETURN;
    END IF;

    SELECT warehouse_id  INTO v_wh1 FROM erp.warehouse  WHERE code = 'ALM-01';
    SELECT price_list_id INTO v_pl1 FROM erp.price_list WHERE name = 'Lista Base';

    -- Entrada inicial (asiento cuadrado + documento + lineas + stock + capas FIFO)
    INSERT INTO erp.journal_entry (memo) VALUES ('Seed: inventario inicial ALM-01') RETURNING je_id INTO v_je1;
    INSERT INTO erp.journal_entry_line (je_id, line_no, account_code, debit, credit) VALUES
        (v_je1, 1, '1150', 1120.00, 0),
        (v_je1, 2, '2105', 0, 1120.00);

    INSERT INTO erp.inventory_doc (doc_type, status, je_id)
    VALUES ('ENTRADA', 'PUBLICADO', v_je1) RETURNING doc_id INTO v_doc1;

    -- 20 de ART-FIFO-01 @ 6 (=120), 20 de ART-PROM-01 @ 5 (=100), 20 de ART-STD-01 @ 45 (=900) => total 1120
    INSERT INTO erp.inventory_doc_line (doc_id, line_no, item_code, warehouse_id, uom_code, qty_entered, qty_base, unit_cost)
    VALUES (v_doc1, 1, 'ART-FIFO-01', v_wh1, 'PZA', 20, 20, 6.00) RETURNING line_id INTO v_line1;

    INSERT INTO erp.inventory_doc_line (doc_id, line_no, item_code, warehouse_id, uom_code, qty_entered, qty_base, unit_cost)
    VALUES (v_doc1, 2, 'ART-PROM-01', v_wh1, 'PZA', 20, 20, 5.00) RETURNING line_id INTO v_line2;

    INSERT INTO erp.inventory_doc_line (doc_id, line_no, item_code, warehouse_id, uom_code, qty_entered, qty_base, unit_cost)
    VALUES (v_doc1, 3, 'ART-STD-01',  v_wh1, 'PZA', 20, 20, 45.00) RETURNING line_id INTO v_line3;

    INSERT INTO erp.item_stock (item_code, warehouse_id, bin_id, on_hand) VALUES
        ('ART-FIFO-01', v_wh1, NULL, 20),
        ('ART-PROM-01', v_wh1, NULL, 20),
        ('ART-STD-01',  v_wh1, NULL, 20);

    PERFORM erp.fn_receipt_cost('ART-FIFO-01', v_wh1, v_line1, 20, 6.00);
    PERFORM erp.fn_receipt_cost('ART-PROM-01', v_wh1, v_line2, 20, 5.00);
    PERFORM erp.fn_receipt_cost('ART-STD-01',  v_wh1, v_line3, 20, 45.00);

    -- Una salida de ejemplo (5 unidades de ART-FIFO-01) para que la consulta de mas vendidos tenga datos
    INSERT INTO erp.journal_entry (memo) VALUES ('Seed: venta inicial 5 pzas ART-FIFO-01') RETURNING je_id INTO v_je2;
    INSERT INTO erp.journal_entry_line (je_id, line_no, account_code, debit, credit) VALUES
        (v_je2, 1, '5100', 30.00, 0),
        (v_je2, 2, '1150', 0, 30.00);

    INSERT INTO erp.inventory_doc (doc_type, status, je_id)
    VALUES ('SALIDA', 'PUBLICADO', v_je2) RETURNING doc_id INTO v_doc2;

    INSERT INTO erp.inventory_doc_line (doc_id, line_no, item_code, warehouse_id, uom_code, qty_entered, qty_base, unit_cost)
    VALUES (v_doc2, 1, 'ART-FIFO-01', v_wh1, 'PZA', 5, -5, 6.00);

    PERFORM erp.fn_issue_cost('ART-FIFO-01', v_wh1, 5);

    UPDATE erp.item_stock
       SET on_hand = on_hand - 5
     WHERE item_code = 'ART-FIFO-01' AND warehouse_id = v_wh1 AND bin_id IS NULL;

    -- Orden de compra y pedido de venta abiertos de ejemplo (para ATP y margenes)
    INSERT INTO erp.purchase_order (supplier_code, status)
    VALUES ('PROV-01', 'ABIERTA') RETURNING po_id INTO v_po_id;

    INSERT INTO erp.purchase_order_line (po_id, line_no, item_code, warehouse_id, qty, qty_received, unit_price)
    VALUES (v_po_id, 1, 'ART-FIFO-01', v_wh1, 30, 0, 6.50);

    INSERT INTO erp.sales_order (customer_code, price_list_id, status)
    VALUES ('CLI-001', v_pl1, 'ABIERTA') RETURNING so_id INTO v_so_id;

    INSERT INTO erp.sales_order_line (so_id, line_no, item_code, warehouse_id, qty, qty_delivered, unit_price)
    VALUES (v_so_id, 1, 'ART-FIFO-01', v_wh1, 5, 5, 15.00),
           (v_so_id, 2, 'ART-STD-01',  v_wh1, 4, 0, 75.00);
END $$;
