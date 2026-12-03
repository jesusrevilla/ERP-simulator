-- =====================================================================
-- Pruebas del componente de trazabilidad (178823)
-- Corre dentro de una transacción y al final hace ROLLBACK: no deja
-- residuos. Si alguna prueba falla, termina con error (exit code ≠ 0).
-- =====================================================================
SET search_path = erp, public;
\set ON_ERROR_STOP on
BEGIN;
-- datos de prueba propios dentro de la misma transacción (se descartan con el ROLLBACK final)
\ir 10_seed_178823.sql

CREATE TEMP TABLE qa_result (id SERIAL, test TEXT, ok BOOLEAN, detail TEXT);

CREATE FUNCTION pg_temp.expect_error(p_test TEXT, p_sql TEXT, p_expected TEXT) RETURNS VOID
LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE p_sql;
    EXCEPTION WHEN OTHERS THEN
        INSERT INTO qa_result(test, ok, detail)
        VALUES (p_test, SQLERRM ILIKE '%' || p_expected || '%', SQLERRM);
        RETURN;
    END;
    INSERT INTO qa_result(test, ok, detail) VALUES (p_test, FALSE, 'se esperaba error: ' || p_expected);
END $$;

CREATE FUNCTION pg_temp.expect_ok(p_test TEXT, p_sql TEXT) RETURNS VOID
LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE p_sql;
    INSERT INTO qa_result(test, ok, detail) VALUES (p_test, TRUE, 'sin error');
EXCEPTION WHEN OTHERS THEN
    INSERT INTO qa_result(test, ok, detail) VALUES (p_test, FALSE, SQLERRM);
END $$;

CREATE FUNCTION pg_temp.check(p_test TEXT, p_cond BOOLEAN, p_detail TEXT) RETURNS VOID
LANGUAGE sql AS $$
    INSERT INTO qa_result(test, ok, detail) VALUES (p_test, COALESCE(p_cond, FALSE), p_detail);
$$;

-- ---------------------------------------------------------------------
-- RN02 / PU02: lotes
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('T01 PU02 salida con lote inexistente',
  $q$SELECT qa178823.post_doc('SALIDA','CLI-01','[{"item":"MED-001","wh":"ALM-CEN","batch_id":999999,"qty":-1}]')$q$,
  'InvalidBatchNumber');

SELECT pg_temp.expect_error('T02 RN02 entrada de artículo por lotes sin lote',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-01','[{"item":"MED-001","wh":"ALM-CEN","qty":10}]')$q$,
  'lote requerido');

SELECT pg_temp.expect_error('T03 RN02 lote de otro artículo',
  format($q$SELECT qa178823.post_doc('SALIDA','CLI-01','[{"item":"MED-002","wh":"ALM-CEN","batch_id":%s,"qty":-1}]')$q$,
         (SELECT batch_id FROM batch WHERE batch_number = 'L-2026-01')),
  'InvalidBatchNumber');

SELECT pg_temp.expect_error('T04 RN02 lote en artículo que no se gestiona por lotes',
  format($q$SELECT qa178823.post_doc('ENTRADA','PROV-01','[{"item":"TOR-001","wh":"ALM-CEN","batch_id":%s,"qty":1}]')$q$,
         (SELECT batch_id FROM batch WHERE batch_number = 'L-2026-01')),
  'no se gestiona por lotes');

SELECT pg_temp.expect_error('T05 RN02 lote sin fecha de caducidad',
  $q$INSERT INTO batch(item_code, batch_number, expiry_date) VALUES ('MED-001','SIN-CAD',NULL)$q$,
  'expiry_date');

SELECT pg_temp.expect_error('T06 fecha de fabricación posterior a la caducidad',
  $q$INSERT INTO batch(item_code, batch_number, manufacture_date, expiry_date)
     VALUES ('MED-001','MAL-01', CURRENT_DATE, CURRENT_DATE - 1)$q$,
  'ck_batch_dates');

SELECT pg_temp.expect_error('T07 artículo que no es de inventario',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-01','[{"item":"SRV-001","wh":"ALM-CEN","qty":1}]')$q$,
  'ItemNotInventory');

-- ---------------------------------------------------------------------
-- PF02 y ciclo de vida de series
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('T08 PF02 entrada de artículo seriado sin series',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-02','[{"item":"LAP-001","wh":"ALM-CEN","qty":2}]')$q$,
  'Asignación de serie requerida');

SELECT pg_temp.expect_error('T09 PF02 cantidad 2 con una sola serie',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-02','[{"item":"LAP-001","wh":"ALM-CEN","qty":2,"serials":["SN-0100"]}]')$q$,
  'SerialRequired');

SELECT pg_temp.expect_ok('T10 entrada seriada correcta (2 series)',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-02','[{"item":"LAP-001","wh":"ALM-CEN","bin":"A-01","qty":2,"serials":["SN-0200","SN-0201"]}]')$q$);
SELECT pg_temp.check('T10b series nuevas quedan EN_STOCK en ALM-CEN / A-01',
  (SELECT bool_and(s.status = 'EN_STOCK' AND w.code = 'ALM-CEN' AND b.code = 'A-01')
     FROM serial_number s JOIN warehouse w USING (warehouse_id) JOIN bin_location b USING (bin_id)
    WHERE s.serial IN ('SN-0200','SN-0201')),
  'status y ubicación actualizados por trg_serial_movement');

SELECT pg_temp.expect_error('T11 entrada de una serie que ya está en stock',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-02','[{"item":"LAP-001","wh":"ALM-CEN","qty":1,"serials":["SN-0002"]}]')$q$,
  'SerialAlreadyInStock');

SELECT pg_temp.expect_ok('T12 salida de serie en stock',
  $q$SELECT qa178823.post_doc('SALIDA','CLI-02','[{"item":"LAP-001","wh":"ALM-CEN","bin":"A-02","qty":-1,"serials":["SN-0002"]}]')$q$);
SELECT pg_temp.check('T12b la serie queda VENDIDO y sin almacén',
  (SELECT status = 'VENDIDO' AND warehouse_id IS NULL AND bin_id IS NULL
     FROM serial_number WHERE serial = 'SN-0002'),
  'SN-0002');

SELECT pg_temp.expect_error('T13 salida de una serie ya vendida',
  $q$SELECT qa178823.post_doc('SALIDA','CLI-03','[{"item":"LAP-001","wh":"ALM-CEN","qty":-1,"serials":["SN-0001"]}]')$q$,
  'SerialNotAvailable');

SELECT pg_temp.expect_error('T14 salida de serie desde otro almacén',
  $q$SELECT qa178823.post_doc('SALIDA','CLI-03','[{"item":"LAP-001","wh":"ALM-NTE","qty":-1,"serials":["SN-0003"]}]')$q$,
  'SerialNotAvailable');

SELECT pg_temp.expect_error('T15 serie de otro artículo',
  $q$SELECT qa178823.post_doc('SALIDA','CLI-03','[{"item":"TOR-001","wh":"ALM-CEN","qty":-1,"serials":["SN-0003"],"serial_item":"LAP-001"}]')$q$,
  'SerialItemMismatch');

SELECT pg_temp.expect_ok('T16 transferencia de serie: salida ALM-CEN, entrada ALM-NTE',
  $q$SELECT qa178823.post_doc('TRANSFERENCIA', NULL,
     '[{"item":"LAP-001","wh":"ALM-CEN","bin":"A-02","qty":-1,"serials":["SN-0003"]},
       {"item":"LAP-001","wh":"ALM-NTE","bin":"N-01","qty":1,"serials":["SN-0003"]}]')$q$);
SELECT pg_temp.check('T16b la serie transferida queda EN_STOCK en ALM-NTE',
  (SELECT s.status = 'EN_STOCK' AND w.code = 'ALM-NTE'
     FROM serial_number s JOIN warehouse w USING (warehouse_id) WHERE s.serial = 'SN-0003'),
  'SN-0003');

SELECT pg_temp.expect_error('T17 serie EN_STOCK sin almacén (CHECK)',
  $q$INSERT INTO serial_number(item_code, serial, status) VALUES ('LAP-001','SN-X','EN_STOCK')$q$,
  'ck_serial_location');

-- ---------------------------------------------------------------------
-- Almacenes y ubicaciones
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('T18 movimiento físico en almacén Drop Ship',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-01','[{"item":"TOR-001","wh":"ALM-DS","qty":5}]')$q$,
  'DropShipNoPhysicalStock');

SELECT pg_temp.expect_error('T19 existencia cargada directo en Drop Ship',
  $q$INSERT INTO item_stock(item_code, warehouse_id, on_hand)
     SELECT 'TOR-001', warehouse_id, 5 FROM warehouse WHERE code = 'ALM-DS'$q$,
  'DropShipNoPhysicalStock');

SELECT pg_temp.expect_error('T20 convertir en Drop Ship un almacén con stock',
  $q$UPDATE warehouse SET type = 'DROP_SHIP' WHERE code = 'ALM-CEN'$q$,
  'DropShipNoPhysicalStock');

SELECT pg_temp.expect_error('T21 ubicación de otro almacén',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-01','[{"item":"TOR-001","wh":"ALM-NTE","bin":"A-01","qty":5}]')$q$,
  'InvalidBinLocation');

SELECT pg_temp.expect_error('T22 movimiento en almacén inactivo',
  $q$SELECT qa178823.post_doc('ENTRADA','PROV-01','[{"item":"TOR-001","wh":"ALM-OLD","qty":5}]')$q$,
  'InactiveWarehouse');

-- ---------------------------------------------------------------------
-- Caducidad
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('T23 venta de un lote caducado',
  $q$SELECT qa178823.post_doc('SALIDA','CLI-01','[{"item":"MED-001","wh":"ALM-CEN","bin":"A-01","batch":"L-2025-09","qty":-1}]')$q$,
  'ExpiredBatch');

SELECT pg_temp.expect_ok('T24 devolución a proveedor de un lote caducado',
  $q$SELECT qa178823.post_doc('DEVOLUCION_ENTRADA','PROV-01','[{"item":"MED-001","wh":"ALM-CEN","bin":"A-01","batch":"L-2025-09","qty":-5}]')$q$);

-- ---------------------------------------------------------------------
-- Inmutabilidad del origen (RN03)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('T25 el origen del documento no se puede modificar',
  $q$UPDATE inventory_doc_origin SET partner_code = 'CLI-03'$q$,
  'ImmutableDocument');

-- ---------------------------------------------------------------------
-- Consultas para el agente
-- ---------------------------------------------------------------------
SELECT pg_temp.check('T26 FEFO para 60 PZA de MED-001: 50 de L-2026-01 y 10 de L-2026-02',
  (SELECT string_agg(batch_number || ':' || qty_to_take::INT, ',' ORDER BY expiry_date)
     FROM fn_suggest_batches_fefo('MED-001', (SELECT warehouse_id FROM warehouse WHERE code = 'ALM-CEN'), 60)) = 'L-2026-01:50,L-2026-02:10',
  (SELECT string_agg(batch_number || ':' || qty_to_take::INT, ',' ORDER BY expiry_date)
     FROM fn_suggest_batches_fefo('MED-001', (SELECT warehouse_id FROM warehouse WHERE code = 'ALM-CEN'), 60)));

SELECT pg_temp.check('T27 lotes que vencen en 30 días: A-77 y L-2026-01',
  (SELECT string_agg(batch_number, ',' ORDER BY expiry_date) FROM fn_batches_expiring(30)) = 'A-77,L-2026-01',
  (SELECT string_agg(batch_number, ',' ORDER BY expiry_date) FROM fn_batches_expiring(30)));

SELECT pg_temp.check('T28 clientes que recibieron el lote L-2026-01',
  (SELECT string_agg(partner_code || ':' || qty_shipped::INT, ',' ORDER BY partner_code)
     FROM fn_batch_customers('MED-001', 'L-2026-01')) = 'CLI-01:30,CLI-02:20',
  (SELECT string_agg(partner_code || ':' || qty_shipped::INT, ',' ORDER BY partner_code)
     FROM fn_batch_customers('MED-001', 'L-2026-01')));

SELECT pg_temp.check('T29 proveedor de origen del lote L-2026-01',
  (SELECT partner_code FROM fn_trace_batch('MED-001', 'L-2026-01') WHERE direction = 'ENTRADA') = 'PROV-01',
  'trazabilidad hacia atrás');

SELECT pg_temp.check('T30 historial de SN-0003: entrada, salida y entrada por transferencia',
  (SELECT string_agg(doc_type || '/' || direction, ',' ORDER BY doc_id, direction DESC)
     FROM fn_serial_history('LAP-001', 'SN-0003')) = 'ENTRADA/ENTRADA,TRANSFERENCIA/SALIDA,TRANSFERENCIA/ENTRADA',
  (SELECT string_agg(doc_type || '/' || direction, ',' ORDER BY doc_id, direction DESC)
     FROM fn_serial_history('LAP-001', 'SN-0003')));

SELECT pg_temp.check('T31 mercancía en recepción: 500 TOR-001',
  (SELECT SUM(on_hand) FROM v_stock_transit_receiving WHERE item_code = 'TOR-001') = 500,
  'v_stock_transit_receiving');

-- ---------------------------------------------------------------------
-- Resultado
-- ---------------------------------------------------------------------
\echo
\echo '===== RESULTADOS PRUEBAS 178823 ====='
SELECT test AS prueba, CASE WHEN ok THEN 'PASA' ELSE 'FALLA' END AS resultado, detail AS detalle
FROM qa_result ORDER BY id;

SELECT COUNT(*) FILTER (WHERE ok) AS pasan, COUNT(*) FILTER (WHERE NOT ok) AS fallan FROM qa_result;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM qa_result WHERE NOT ok) THEN
        RAISE EXCEPTION 'Hay pruebas que fallan';
    END IF;
END $$;

ROLLBACK;
