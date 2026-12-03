-- =====================================================================
-- Datos de prueba y utilería para el componente de trazabilidad (178823)
-- Las fechas son relativas a CURRENT_DATE para que las pruebas no caduquen.
-- =====================================================================
SET search_path = erp, public;

CREATE SCHEMA IF NOT EXISTS qa178823;

-- ---------------------------------------------------------------------
-- qa178823.post_doc: publica un documento de inventario de prueba.
-- Simula lo que hará sp_post_inventory_movement (182134): asiento
-- cuadrado, documento, líneas, series y actualización de existencias.
--
-- p_lines: [{"item":"MED-001","wh":"ALM-CEN","bin":"A-01",
--            "batch":"L-1","expiry":"2027-01-01","qty":10,
--            "serials":["SN-1"], "serial_item":"LAP-001", "batch_id": 123}]
--   qty > 0 entrada, qty < 0 salida (en unidad base PZA).
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION qa178823.post_doc(p_type erp.inv_doc_type,
                                             p_partner VARCHAR,
                                             p_lines JSONB)
RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    v_je    BIGINT;
    v_doc   BIGINT;
    v_line  JSONB;
    v_no    INT := 0;
    v_lid   BIGINT;
    v_wh    INT;
    v_bin   INT;
    v_batch BIGINT;
    v_qty   NUMERIC;
    v_sn    TEXT;
    v_sid   BIGINT;
BEGIN
    SET CONSTRAINTS ALL DEFERRED;

    INSERT INTO erp.journal_entry(memo) VALUES ('QA ' || p_type) RETURNING je_id INTO v_je;
    INSERT INTO erp.journal_entry_line VALUES (v_je, 1, '115', 1, 0), (v_je, 2, '501', 0, 1);
    INSERT INTO erp.inventory_doc(doc_type, je_id) VALUES (p_type, v_je) RETURNING doc_id INTO v_doc;
    IF p_partner IS NOT NULL THEN
        INSERT INTO erp.inventory_doc_origin(doc_id, partner_code) VALUES (v_doc, p_partner);
    END IF;

    FOR v_line IN SELECT * FROM jsonb_array_elements(p_lines) LOOP
        v_no  := v_no + 1;
        v_qty := (v_line->>'qty')::NUMERIC;
        SELECT warehouse_id INTO v_wh FROM erp.warehouse WHERE code = v_line->>'wh';
        v_bin := NULL;
        IF v_line ? 'bin' THEN
            SELECT bin_id INTO v_bin FROM erp.bin_location WHERE code = v_line->>'bin'
             ORDER BY (warehouse_id = v_wh) DESC LIMIT 1;  -- otra ubicación solo para la prueba negativa
        END IF;

        v_batch := NULL;
        IF v_line ? 'batch_id' THEN
            v_batch := (v_line->>'batch_id')::BIGINT;
        ELSIF v_line ? 'batch' THEN
            SELECT batch_id INTO v_batch FROM erp.batch
             WHERE item_code = v_line->>'item' AND batch_number = v_line->>'batch';
            IF v_batch IS NULL THEN
                INSERT INTO erp.batch(item_code, batch_number, expiry_date)
                VALUES (v_line->>'item', v_line->>'batch', (v_line->>'expiry')::DATE)
                RETURNING batch_id INTO v_batch;
            END IF;
        END IF;

        INSERT INTO erp.inventory_doc_line(doc_id, line_no, item_code, warehouse_id, bin_id,
                                           batch_id, uom_code, qty_entered, qty_base, unit_cost)
        VALUES (v_doc, v_no, v_line->>'item', v_wh, v_bin, v_batch, 'PZA', abs(v_qty), v_qty, 1)
        RETURNING line_id INTO v_lid;

        FOR v_sn IN SELECT jsonb_array_elements_text(COALESCE(v_line->'serials', '[]')) LOOP
            -- "serial_item" permite apuntar a una serie de otro artículo (prueba negativa)
            SELECT serial_id INTO v_sid FROM erp.serial_number
             WHERE item_code = COALESCE(v_line->>'serial_item', v_line->>'item') AND serial = v_sn;
            IF v_sid IS NULL THEN
                INSERT INTO erp.serial_number(item_code, serial, status, warehouse_id)
                VALUES (v_line->>'item', v_sn, 'EN_STOCK', v_wh)
                RETURNING serial_id INTO v_sid;
            END IF;
            INSERT INTO erp.inventory_doc_line_serial(line_id, serial_id) VALUES (v_lid, v_sid);
        END LOOP;

        -- (UPDATE primero: el CHECK on_hand >= 0 se evalúa antes de ON CONFLICT)
        UPDATE erp.item_stock SET on_hand = on_hand + v_qty, updated_at = now()
         WHERE item_code = v_line->>'item' AND warehouse_id = v_wh
           AND COALESCE(bin_id, 0) = COALESCE(v_bin, 0);
        IF NOT FOUND THEN
            INSERT INTO erp.item_stock(item_code, warehouse_id, bin_id, on_hand)
            VALUES (v_line->>'item', v_wh, v_bin, v_qty);
        END IF;

        IF v_batch IS NOT NULL THEN
            UPDATE erp.batch_stock SET qty = qty + v_qty
             WHERE batch_id = v_batch AND warehouse_id = v_wh;
            IF NOT FOUND THEN
                INSERT INTO erp.batch_stock(batch_id, warehouse_id, qty) VALUES (v_batch, v_wh, v_qty);
            END IF;
        END IF;
    END LOOP;

    -- dispara ahora las validaciones diferidas (series, asiento, documento con líneas)
    SET CONSTRAINTS ALL IMMEDIATE;
    RETURN v_doc;
END $$;

-- ---------------------------------------------------------------------
-- Catálogos
-- ---------------------------------------------------------------------
-- (el trigger de 182679 agrega la unidad base PZA con factor 1)
INSERT INTO uom_group(name, base_uom) VALUES ('QA178823 Piezas', 'PZA');
INSERT INTO uom_conversion (uom_group_id, uom_code, factor_to_base)
SELECT uom_group_id, 'CAJA', 50 FROM uom_group WHERE name = 'QA178823 Piezas';

INSERT INTO item(item_code, description, batch_managed, serial_managed, uom_group_id)
SELECT v.code, v.descr, v.b, v.s, g.uom_group_id
FROM (VALUES ('MED-001', 'Paracetamol 500 mg',   TRUE,  FALSE),
             ('MED-002', 'Amoxicilina 250 mg',   TRUE,  FALSE),
             ('LAP-001', 'Laptop 14" (seriada)', FALSE, TRUE),
             ('TOR-001', 'Tornillo 1/4"',        FALSE, FALSE)) AS v(code, descr, b, s)
CROSS JOIN uom_group g WHERE g.name = 'QA178823 Piezas';
INSERT INTO item(item_code, description, is_inventory_item, uom_group_id)
SELECT 'SRV-001', 'Servicio de instalación', FALSE, uom_group_id FROM uom_group WHERE name = 'QA178823 Piezas';

INSERT INTO warehouse(code, name, type, active) VALUES
 ('ALM-CEN', 'Almacén central',              'NORMAL',    TRUE),
 ('ALM-REC', 'Andén de recepción',           'RECEPCION', TRUE),
 ('ALM-TRA', 'Mercancía en tránsito',        'TRANSITO',  TRUE),
 ('ALM-DS',  'Envío directo (Drop Ship)',    'DROP_SHIP', TRUE),
 ('ALM-OLD', 'Almacén cerrado',              'NORMAL',    FALSE),
 ('ALM-NTE', 'Almacén norte',                'NORMAL',    TRUE);

INSERT INTO bin_location(warehouse_id, code)
SELECT w.warehouse_id, b.code FROM (VALUES ('ALM-CEN', 'A-01'), ('ALM-CEN', 'A-02'),
                                           ('ALM-REC', 'R-01'), ('ALM-NTE', 'N-01')) AS b(wh, code)
JOIN warehouse w ON w.code = b.wh;

INSERT INTO business_partner VALUES
 ('PROV-01', 'Farmacéutica del Centro', FALSE, TRUE),
 ('PROV-02', 'TechSupply MX',           FALSE, TRUE),
 ('CLI-01',  'Hospital San Luis',       TRUE,  FALSE),
 ('CLI-02',  'Farmacia Potosina',       TRUE,  FALSE),
 ('CLI-03',  'Distribuidora Norte',     TRUE,  FALSE)
ON CONFLICT (partner_code) DO NOTHING;   -- PROV-01 ya existe en 99_seeds.sql (también es proveedor)

INSERT INTO gl_account VALUES ('115', 'Inventario'), ('501', 'Costo de ventas / Proveedores')
ON CONFLICT (account_code) DO NOTHING;

-- ---------------------------------------------------------------------
-- Movimientos
-- ---------------------------------------------------------------------
SELECT qa178823.post_doc('ENTRADA', 'PROV-01', jsonb_build_array(
  jsonb_build_object('item','MED-001','wh','ALM-CEN','bin','A-01','batch','L-2026-01','expiry', CURRENT_DATE + 20,  'qty',100),
  jsonb_build_object('item','MED-001','wh','ALM-CEN','bin','A-02','batch','L-2026-02','expiry', CURRENT_DATE + 200, 'qty',50),
  jsonb_build_object('item','MED-001','wh','ALM-CEN','bin','A-01','batch','L-2025-09','expiry', CURRENT_DATE - 10,  'qty',5),
  jsonb_build_object('item','MED-002','wh','ALM-CEN','bin','A-02','batch','A-77',     'expiry', CURRENT_DATE + 5,   'qty',40)));

SELECT qa178823.post_doc('ENTRADA', 'PROV-02', jsonb_build_array(
  jsonb_build_object('item','LAP-001','wh','ALM-CEN','bin','A-02','qty',3,
                     'serials', jsonb_build_array('SN-0001','SN-0002','SN-0003'))));

SELECT qa178823.post_doc('ENTRADA', NULL, jsonb_build_array(
  jsonb_build_object('item','TOR-001','wh','ALM-REC','bin','R-01','qty',500)));

SELECT qa178823.post_doc('SALIDA', 'CLI-01', jsonb_build_array(
  jsonb_build_object('item','MED-001','wh','ALM-CEN','bin','A-01','batch','L-2026-01','qty',-30),
  jsonb_build_object('item','LAP-001','wh','ALM-CEN','bin','A-02','qty',-1,
                     'serials', jsonb_build_array('SN-0001'))));

SELECT qa178823.post_doc('SALIDA', 'CLI-02', jsonb_build_array(
  jsonb_build_object('item','MED-001','wh','ALM-CEN','bin','A-01','batch','L-2026-01','qty',-20)));

SELECT qa178823.post_doc('SALIDA', 'CLI-03', jsonb_build_array(
  jsonb_build_object('item','MED-002','wh','ALM-CEN','bin','A-02','batch','A-77','qty',-15)));
