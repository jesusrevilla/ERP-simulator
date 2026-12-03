-- =====================================================================
-- 07_pruebas.sql - Pruebas automáticas (unitarias y funcionales) en SQL
-- Autor: Diego (INFERNUSRT23) - 182735
-- ---------------------------------------------------------------------
-- Ejecutar DESPUÉS de 00..05:
--   psql -v ON_ERROR_STOP=1 -d erp_bp -f 07_pruebas.sql
-- Todo corre dentro de una transacción que termina en ROLLBACK, así que
-- las pruebas no alteran los datos. Si alguna falla, el script termina
-- con error (código de salida <> 0) y GitHub Actions marca el job en rojo.
-- =====================================================================
\set ON_ERROR_STOP on
SET client_min_messages TO warning;
BEGIN;
SET search_path TO bp, public;
\o /dev/null

CREATE TEMP TABLE test_results (
    test_id   TEXT PRIMARY KEY,
    test_name TEXT NOT NULL,
    passed    BOOLEAN NOT NULL,
    detail    TEXT
);

-- Ejecuta una sentencia que DEBE fallar con el SQLSTATE indicado
CREATE FUNCTION pg_temp.expect_error(p_id TEXT, p_name TEXT, p_sql TEXT, p_state TEXT)
RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE p_sql;
        INSERT INTO test_results VALUES (p_id, p_name, FALSE, 'No falló: se esperaba ' || p_state);
    EXCEPTION WHEN OTHERS THEN
        INSERT INTO test_results VALUES (p_id, p_name, SQLSTATE = p_state,
            format('[%s] %s', SQLSTATE, SQLERRM));
    END;
END;
$$;

-- Registra una condición booleana
CREATE FUNCTION pg_temp.check_that(p_id TEXT, p_name TEXT, p_ok BOOLEAN, p_detail TEXT)
RETURNS VOID LANGUAGE sql AS $$
    INSERT INTO test_results VALUES (p_id, p_name, COALESCE(p_ok, FALSE), p_detail);
$$;

-- ---------------------------------------------------------------------
-- Pruebas unitarias: restricciones del dato maestro
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('U01', 'CardCode duplicado se rechaza',
    $$INSERT INTO bp.business_partners (card_code, card_name, card_type, group_code, tax_id, currency_code, terms_code)
      VALUES ('BP-V-001', 'Duplicado', 'V', 100, 'DUP990101AAA', 'MXN', 'NET30')$$, '23505');

SELECT pg_temp.expect_error('U02', 'RFC (tax_id) obligatorio',
    $$INSERT INTO bp.business_partners (card_code, card_name, card_type, group_code, tax_id, currency_code, terms_code)
      VALUES ('BP-V-090', 'Sin RFC', 'V', 100, NULL, 'MXN', 'NET30')$$, '23502');

SELECT pg_temp.expect_error('U03', 'RFC con formato inválido se rechaza',
    $$INSERT INTO bp.business_partners (card_code, card_name, card_type, group_code, tax_id, currency_code, terms_code)
      VALUES ('BP-V-091', 'RFC malo', 'V', 100, 'RFC-INVALIDO', 'MXN', 'NET30')$$, '23514');

SELECT pg_temp.expect_error('U04', 'Grupo inexistente viola la llave foránea',
    $$INSERT INTO bp.business_partners (card_code, card_name, card_type, group_code, tax_id, currency_code, terms_code)
      VALUES ('BP-V-092', 'Sin grupo', 'V', 999, 'SGR990101AAA', 'MXN', 'NET30')$$, '23503');

SELECT pg_temp.expect_error('U05', 'Un Lead no puede tener límite de crédito',
    $$INSERT INTO bp.business_partners (card_code, card_name, card_type, group_code, tax_id, currency_code, terms_code, credit_limit)
      VALUES ('BP-L-090', 'Lead con crédito', 'L', 300, 'LCR990101AAA', 'MXN', 'CONTADO', 5000)$$, '23514');

SELECT pg_temp.expect_error('U06', 'Bloqueo sin motivo se rechaza',
    $$UPDATE bp.business_partners SET blocked_all = TRUE WHERE card_code = 'BP-V-001'$$, '23514');

SELECT pg_temp.expect_error('U07', 'Solo un proveedor preferente por artículo',
    $$UPDATE bp.supplier_item_rules SET is_preferred = TRUE
      WHERE card_code = 'BP-V-002' AND item_code = 'CPU-RYZEN7'$$, '23505');

SELECT pg_temp.expect_error('U08', 'Regla de compra solo para proveedores (V)',
    $$INSERT INTO bp.supplier_item_rules (card_code, item_code, lead_time_days, moq, unit_price, currency_code)
      VALUES ('BP-C-001', 'CPU-RYZEN7', 5, 1, 100, 'MXN')$$, '23514');

SELECT pg_temp.expect_error('U09', 'Solo una dirección predeterminada por tipo',
    $$INSERT INTO bp.partner_addresses (card_code, address_type, street, city, state, postal_code, is_default)
      VALUES ('BP-C-001', 'SHIP_TO', 'Otra 1', 'SLP', 'SLP', '78000', TRUE)$$, '23505');

SELECT pg_temp.expect_error('U10', 'Código postal mexicano de 5 dígitos',
    $$INSERT INTO bp.partner_addresses (card_code, address_type, street, city, state, postal_code)
      VALUES ('BP-C-001', 'BILL_TO', 'Calle 1', 'SLP', 'SLP', '7823')$$, '23514');

SELECT pg_temp.expect_error('U11', 'Correo de contacto con formato inválido',
    $$INSERT INTO bp.partner_contacts (card_code, full_name, email)
      VALUES ('BP-C-001', 'Correo malo', 'no-es-correo')$$, '23514');

SELECT pg_temp.expect_error('U12', 'CoA aprobado exige revisor y fecha',
    $$UPDATE bp.supplier_certificates SET coa_status = 'APPROVED' WHERE lot_number = 'L-MB-001'$$, '23514');

SELECT pg_temp.expect_error('U13', 'Ventana de entrega con fin antes del inicio',
    $$INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
      SELECT 'SO-9001', 'BP-C-001', address_id, CURRENT_DATE + 10, CURRENT_DATE + 5, 'MXN'
      FROM bp.partner_addresses WHERE card_code = 'BP-C-001' AND address_type = 'SHIP_TO'$$, '23514');

SELECT pg_temp.expect_error('U14', 'Dirección de entrega de otro socio se rechaza',
    $$INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
      SELECT 'SO-9002', 'BP-C-001', address_id, CURRENT_DATE + 1, CURRENT_DATE + 5, 'MXN'
      FROM bp.partner_addresses WHERE card_code = 'BP-C-002' AND address_type = 'SHIP_TO' AND is_default$$, '23503');

SELECT pg_temp.expect_error('U15', 'No se borra un socio con historial de documentos',
    $$DELETE FROM bp.business_partners WHERE card_code = 'BP-C-003'$$, '23503');

SELECT pg_temp.expect_error('U16', 'Cambio de tipo Proveedor -> Cliente prohibido',
    $$UPDATE bp.business_partners SET card_type = 'C' WHERE card_code = 'BP-V-002'$$, '23514');

-- ---------------------------------------------------------------------
-- Pruebas funcionales: reglas de negocio de ventas
-- ---------------------------------------------------------------------
-- F01 = prueba funcional BP-01 (PruebaFuncional179019.md): saldo 8,500 + 2,500 > 10,000
INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
SELECT 'SO-9100', 'BP-C-001', address_id, CURRENT_DATE + 3, CURRENT_DATE + 7, 'MXN'
FROM bp.partner_addresses WHERE card_code = 'BP-C-001' AND address_type = 'SHIP_TO';

SELECT pg_temp.expect_error('F01', 'BP-01: crédito excedido (8,500 + 2,500 > 10,000) bloquea la línea',
    $$INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price)
      VALUES ('SO-9100', 1, 'RAM-16DDR5', 5, 500.00)$$, '23514');

INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price)
VALUES ('SO-9100', 1, 'RAM-16DDR5', 2, 500.00);
SELECT pg_temp.check_that('F02', 'Dentro del crédito (8,500 + 1,000) sí se acepta y el total se recalcula',
    (SELECT total_amount = 1000 FROM bp.customer_orders WHERE customer_order_id = 'SO-9100'),
    (SELECT 'total=' || total_amount FROM bp.customer_orders WHERE customer_order_id = 'SO-9100'));

SELECT pg_temp.check_that('F03', 'La exposición ahora incluye el pedido abierto',
    (SELECT exposure = 9500 AND available_credit = 500 FROM bp.vw_customer_credit_exposure WHERE card_code = 'BP-C-001'),
    (SELECT format('exposure=%s available=%s', exposure, available_credit) FROM bp.vw_customer_credit_exposure WHERE card_code = 'BP-C-001'));

SELECT pg_temp.expect_error('F04', 'Cliente bloqueado para ventas no recibe pedidos',
    $$INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
      SELECT 'SO-9101', 'BP-C-004', address_id, CURRENT_DATE + 1, CURRENT_DATE + 5, 'MXN'
      FROM bp.partner_addresses WHERE card_code = 'BP-C-004'$$, '23514');

SELECT pg_temp.expect_error('F05', 'Cliente inactivo no recibe pedidos',
    $$INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
      SELECT 'SO-9102', 'BP-C-003', address_id, CURRENT_DATE + 1, CURRENT_DATE + 5, 'MXN'
      FROM bp.partner_addresses WHERE card_code = 'BP-C-003'$$, '23514');

SELECT pg_temp.expect_error('F06', 'Moneda del pedido distinta a la del cliente',
    $$INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
      SELECT 'SO-9103', 'BP-C-002', address_id, CURRENT_DATE + 1, CURRENT_DATE + 5, 'USD'
      FROM bp.partner_addresses WHERE card_code = 'BP-C-002' AND address_type = 'SHIP_TO' AND is_default$$, '23514');

SELECT pg_temp.expect_error('F07', 'Un Lead no puede recibir pedidos de venta',
    $$INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
      SELECT 'SO-9104', 'BP-L-001', address_id, CURRENT_DATE + 1, CURRENT_DATE + 5, 'MXN'
      FROM bp.partner_addresses WHERE card_code = 'BP-L-001' AND address_type = 'SHIP_TO'$$, '23514');

SELECT pg_temp.expect_error('F08', 'Un pedido en producción ya no admite líneas',
    $$INSERT INTO bp.customer_order_lines (customer_order_id, line_no, item_code, quantity, unit_price)
      VALUES ('SO-0003', 2, 'PSU-650W', 1, 10)$$, '23514');

-- Conversión Lead -> Cliente conservando historial
CALL bp.sp_convert_lead('BP-L-001', 200::SMALLINT, 30000, 'NET30');
SELECT pg_temp.check_that('F09', 'Lead convertido a Cliente conserva direcciones y contactos',
    (SELECT p.card_type = 'C' AND p.converted_at IS NOT NULL
            AND (SELECT COUNT(*) FROM bp.partner_addresses a WHERE a.card_code = p.card_code) = 2
            AND (SELECT COUNT(*) FROM bp.partner_contacts  c WHERE c.card_code = p.card_code) = 1
     FROM bp.business_partners p WHERE p.card_code = 'BP-L-001'),
    'tipo=C, 2 direcciones, 1 contacto');

INSERT INTO bp.customer_orders (customer_order_id, card_code, ship_to_address_id, delivery_window_start, delivery_window_end, currency_code)
SELECT 'SO-9105', 'BP-L-001', address_id, CURRENT_DATE + 2, CURRENT_DATE + 9, 'MXN'
FROM bp.partner_addresses WHERE card_code = 'BP-L-001' AND address_type = 'SHIP_TO';
SELECT pg_temp.check_that('F10', 'El cliente convertido ya puede recibir pedidos',
    EXISTS (SELECT 1 FROM bp.customer_orders WHERE customer_order_id = 'SO-9105'), 'SO-9105 creado');

SELECT pg_temp.expect_error('F11', 'Un Cliente no puede regresar a Lead',
    $$UPDATE bp.business_partners SET card_type = 'L', credit_limit = 0 WHERE card_code = 'BP-L-001'$$, '23514');

-- ---------------------------------------------------------------------
-- Pruebas funcionales: compras / MRP / calidad
-- ---------------------------------------------------------------------
SELECT pg_temp.check_that('F12', 'BP-SUPP-01: se necesitan 15 y el múltiplo es 50 -> sugiere 50',
    (SELECT suggested_qty = 50 AND card_code = 'BP-V-002'
     FROM bp.fn_suggest_purchase('PSU-650W', 15, CURRENT_DATE + 30)),
    (SELECT format('%s x %s', card_code, suggested_qty) FROM bp.fn_suggest_purchase('PSU-650W', 15, CURRENT_DATE + 30)));

SELECT pg_temp.check_that('F13', 'Lead time: liberación = necesidad - 14 días; 23 piezas -> 25 (múltiplo 5)',
    (SELECT card_code = 'BP-V-001' AND suggested_qty = 25 AND release_date = CURRENT_DATE + 16 AND is_preferred
     FROM bp.fn_suggest_purchase('CPU-RYZEN7', 23, CURRENT_DATE + 30)),
    (SELECT format('%s x %s liberar %s', card_code, suggested_qty, release_date) FROM bp.fn_suggest_purchase('CPU-RYZEN7', 23, CURRENT_DATE + 30)));

SELECT pg_temp.check_that('F14', 'Preferente bloqueado -> usa alternativo elegible (BP-V-004, MOQ 50)',
    (SELECT card_code = 'BP-V-004' AND NOT is_preferred AND suggested_qty = 50
     FROM bp.fn_suggest_purchase('SSD-1TB', 23, CURRENT_DATE + 30)),
    (SELECT selection_reason FROM bp.fn_suggest_purchase('SSD-1TB', 23, CURRENT_DATE + 30)));

SELECT pg_temp.expect_error('F15', 'Orden de compra a proveedor bloqueado se rechaza',
    $$INSERT INTO bp.purchase_orders (card_code, item_code, quantity, planned_release_date)
      VALUES ('BP-V-003', 'SSD-1TB', 20, CURRENT_DATE)$$, '23514');

SELECT pg_temp.expect_error('F16', 'Orden de compra debajo del MOQ se rechaza',
    $$INSERT INTO bp.purchase_orders (card_code, item_code, quantity, planned_release_date)
      VALUES ('BP-V-001', 'CPU-RYZEN7', 5, CURRENT_DATE)$$, '23514');

SELECT pg_temp.expect_error('F17', 'Orden de compra que no es múltiplo se rechaza',
    $$INSERT INTO bp.purchase_orders (card_code, item_code, quantity, planned_release_date)
      VALUES ('BP-V-001', 'CPU-RYZEN7', 12, CURRENT_DATE)$$, '23514');

SELECT pg_temp.expect_error('F18', 'Orden de compra sin regla proveedor-artículo se rechaza',
    $$INSERT INTO bp.purchase_orders (card_code, item_code, quantity, planned_release_date)
      VALUES ('BP-V-004', 'CPU-RYZEN7', 10, CURRENT_DATE)$$, '23503');

DO $$
DECLARE v_po INTEGER;
BEGIN
    v_po := bp.fn_create_po_from_mrp('CPU-RYZEN7', 23, CURRENT_DATE + 30);
    PERFORM pg_temp.check_that('F19', 'MRP genera OC heredando precio y fecha esperada del acuerdo',
        (SELECT source = 'MRP' AND quantity = 25 AND unit_price = 4200 AND currency_code = 'MXN'
                AND expected_delivery = CURRENT_DATE + 30
         FROM bp.purchase_orders WHERE po_id = v_po),
        'OC ' || v_po);
END;
$$;

SELECT pg_temp.check_that('F20', 'BP-SUPP-03: lote sin CoA aprobado no se libera; con CoA aprobado sí',
    NOT bp.fn_is_lot_released('BP-V-001', 'MB-B650', 'L-MB-001')
    AND bp.fn_is_lot_released('BP-V-001', 'CPU-RYZEN7', 'L-CPU-001')
    AND bp.fn_is_lot_released('BP-V-002', 'PSU-650W', 'CUALQUIERA'),   -- PSU no requiere CoA
    'L-MB-001 retenido, L-CPU-001 liberado, PSU sin CoA requerido');

-- ---------------------------------------------------------------------
-- Pruebas de trazabilidad
-- ---------------------------------------------------------------------
UPDATE bp.business_partners SET credit_limit = 12000 WHERE card_code = 'BP-C-001';
SELECT pg_temp.check_that('T01', 'La auditoría guarda valor anterior y nuevo',
    (SELECT (old_data ->> 'credit_limit')::NUMERIC = 10000 AND (new_data ->> 'credit_limit')::NUMERIC = 12000
     FROM bp.audit_log WHERE table_name = 'business_partners' AND record_key = 'BP-C-001' AND operation = 'UPDATE'
     ORDER BY audit_id DESC LIMIT 1),
    'credit_limit 10000 -> 12000');

SELECT * FROM bp.fn_attempt_document('BP-C-004', 'SALES_ORDER', 1000, 'MXN') \gset attempt_
SELECT pg_temp.check_that('T02', 'Intento rechazado queda registrado con su motivo',
    (SELECT decision = 'REJECTED' AND reason LIKE 'Cliente bloqueado%'
     FROM bp.document_attempts WHERE card_code = 'BP-C-004' ORDER BY attempt_id DESC LIMIT 1),
    :'attempt_decision_reason');

SELECT pg_temp.check_that('T03', 'Vista de riesgo detecta pedido vencido y en riesgo',
    (SELECT COUNT(*) FILTER (WHERE delivery_risk = 'VENCIDO') = 1
            AND COUNT(*) FILTER (WHERE delivery_risk = 'EN_RIESGO') = 1
     FROM bp.vw_open_orders_delivery WHERE card_code = 'BP-C-002'),
    'SO-0003 VENCIDO, SO-0001 EN_RIESGO');

SELECT pg_temp.check_that('T04', 'Scorecard: BP-V-001 tiene 75% de puntualidad',
    (SELECT on_time_pct = 75.0 FROM bp.vw_supplier_scorecard WHERE card_code = 'BP-V-001'),
    (SELECT 'on_time_pct=' || on_time_pct FROM bp.vw_supplier_scorecard WHERE card_code = 'BP-V-001'));

-- ---------------------------------------------------------------------
-- Integración con public.mrp_recommendations (si existe)
-- ---------------------------------------------------------------------
DO $$
DECLARE v_id INTEGER; r RECORD;
BEGIN
    IF to_regclass('bp.vw_mrp_recommendations_validated') IS NULL THEN
        PERFORM pg_temp.check_that('I00', 'Integración MRP omitida (tablas de integración no cargadas)', TRUE, 'omitida');
        RETURN;
    END IF;

    SELECT recommendation_id INTO v_id FROM bp.vw_mrp_recommendations_validated
    WHERE supplier_code = 'BP-V-001' AND item_code = 'CPU-RYZEN7' AND status = 'pending' LIMIT 1;
    SELECT * INTO r FROM bp.fn_approve_mrp_recommendation(v_id);
    PERFORM pg_temp.check_that('I01', 'Recomendación válida del MRP -> OC aprobada',
        r.result_status = 'approved' AND r.po_id IS NOT NULL, r.message);

    SELECT recommendation_id INTO v_id FROM bp.vw_mrp_recommendations_validated
    WHERE supplier_code = 'BP-V-003' AND status = 'pending' LIMIT 1;
    SELECT * INTO r FROM bp.fn_approve_mrp_recommendation(v_id);
    PERFORM pg_temp.check_that('I02', 'Recomendación con proveedor bloqueado -> rechazada',
        r.result_status = 'rejected', r.message);

    SELECT recommendation_id INTO v_id FROM bp.vw_mrp_recommendations_validated
    WHERE supplier_code = 'BP-V-001' AND item_code = 'RAM-16DDR5' AND status = 'pending' LIMIT 1;
    SELECT * INTO r FROM bp.fn_approve_mrp_recommendation(v_id);
    PERFORM pg_temp.check_that('I03', 'Recomendación debajo del MOQ -> rechazada',
        r.result_status = 'rejected', r.message);

    SELECT recommendation_id INTO v_id FROM bp.vw_mrp_recommendations_validated
    WHERE supplier_code = 'PROV-X99' AND status = 'pending' LIMIT 1;
    SELECT * INTO r FROM bp.fn_approve_mrp_recommendation(v_id);
    PERFORM pg_temp.check_that('I04', 'supplier_code sin CardCode -> rechazada',
        r.result_status = 'rejected', r.message);
END;
$$;

-- ---------------------------------------------------------------------
-- Resumen
-- ---------------------------------------------------------------------
\o
\echo
\echo '================ RESULTADOS DE PRUEBAS - 182735 ================'
SELECT test_id AS id,
       CASE WHEN passed THEN 'PASS' ELSE 'FAIL' END AS resultado,
       test_name AS prueba,
       left(detail, 110) AS detalle
FROM test_results
ORDER BY CASE left(test_id, 1) WHEN 'U' THEN 1 WHEN 'F' THEN 2 WHEN 'T' THEN 3 ELSE 4 END, test_id;

SELECT COUNT(*) AS total,
       COUNT(*) FILTER (WHERE passed)     AS aprobadas,
       COUNT(*) FILTER (WHERE NOT passed) AS fallidas
FROM test_results;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM test_results WHERE NOT passed) THEN
        RAISE EXCEPTION 'Hay pruebas fallidas';
    END IF;
END;
$$;

ROLLBACK;
