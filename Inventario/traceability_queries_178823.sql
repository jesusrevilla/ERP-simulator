-- =====================================================================
-- MÓDULO DE INVENTARIO ERP - Consultas de trazabilidad para agentes
-- Autor: 178823
-- Consumidor principal: agente inteligente de caducidades y retiro
-- de producto (recall).
-- =====================================================================
SET search_path = erp, public;

-- ---------------------------------------------------------------------
-- Q1. Existencia por lote con estado de caducidad
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_batch_expiry AS
SELECT b.item_code,
       i.description,
       b.batch_id,
       b.batch_number,
       b.expiry_date,
       (b.expiry_date - CURRENT_DATE)            AS days_to_expiry,
       w.code                                    AS warehouse_code,
       w.type                                    AS warehouse_type,
       bs.qty,
       CASE WHEN b.expiry_date <  CURRENT_DATE      THEN 'CADUCADO'
            WHEN b.expiry_date <= CURRENT_DATE + 30 THEN 'POR_VENCER'
            ELSE 'VIGENTE' END                   AS expiry_status
FROM batch b
JOIN item i         ON i.item_code = b.item_code
JOIN batch_stock bs ON bs.batch_id = b.batch_id
JOIN warehouse w    ON w.warehouse_id = bs.warehouse_id
WHERE bs.qty > 0;

-- ---------------------------------------------------------------------
-- Q2. Lotes que vencen en los próximos N días (incluye los ya caducados)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_batches_expiring(p_days INT DEFAULT 30)
RETURNS TABLE (item_code VARCHAR, batch_number VARCHAR, expiry_date DATE,
               days_to_expiry INT, warehouse_code VARCHAR, qty NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT v.item_code, v.batch_number, v.expiry_date, v.days_to_expiry,
           v.warehouse_code, v.qty
    FROM v_batch_expiry v
    WHERE v.expiry_date <= CURRENT_DATE + p_days
    ORDER BY v.expiry_date, v.item_code;
$$;

-- ---------------------------------------------------------------------
-- Q3. Propuesta FEFO (First Expired, First Out): qué lotes surtir y
-- cuánto tomar de cada uno. Excluye lotes caducados.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_suggest_batches_fefo(p_item_code VARCHAR,
                                                   p_warehouse_id INT,
                                                   p_qty NUMERIC)
RETURNS TABLE (batch_id BIGINT, batch_number VARCHAR, expiry_date DATE,
               available NUMERIC, qty_to_take NUMERIC)
LANGUAGE sql STABLE AS $$
    WITH ordered AS (
        SELECT b.batch_id, b.batch_number, b.expiry_date, bs.qty AS available,
               SUM(bs.qty) OVER (ORDER BY b.expiry_date, b.batch_id) - bs.qty AS taken_before
        FROM batch b
        JOIN batch_stock bs ON bs.batch_id = b.batch_id
        WHERE b.item_code = p_item_code
          AND bs.warehouse_id = p_warehouse_id
          AND bs.qty > 0
          AND b.expiry_date >= CURRENT_DATE
    )
    SELECT batch_id, batch_number, expiry_date, available,
           LEAST(available, p_qty - taken_before) AS qty_to_take
    FROM ordered
    WHERE taken_before < p_qty
    ORDER BY expiry_date, batch_id;
$$;

-- ---------------------------------------------------------------------
-- Q4. Series por estado y artículo
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_serials_by_status AS
SELECT s.item_code,
       COUNT(*) FILTER (WHERE s.status = 'EN_STOCK')    AS en_stock,
       COUNT(*) FILTER (WHERE s.status = 'EN_TRANSITO') AS en_transito,
       COUNT(*) FILTER (WHERE s.status = 'VENDIDO')     AS vendidas,
       COUNT(*)                                         AS total
FROM serial_number s
GROUP BY s.item_code;

-- ---------------------------------------------------------------------
-- Q5. Mercancía en almacenes de tránsito y de recepción (pendiente de acomodo)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_stock_transit_receiving AS
SELECT w.code AS warehouse_code, w.type AS warehouse_type,
       st.item_code, bl.code AS bin_code, st.on_hand, st.updated_at
FROM item_stock st
JOIN warehouse w ON w.warehouse_id = st.warehouse_id
LEFT JOIN bin_location bl ON bl.bin_id = st.bin_id
WHERE w.type IN ('TRANSITO', 'RECEPCION') AND st.on_hand > 0;

-- ---------------------------------------------------------------------
-- Q6. Trazabilidad de un lote: todos sus movimientos con el socio de negocio
-- (hacia atrás = entradas de proveedor, hacia adelante = salidas a clientes)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trace_batch(p_item_code VARCHAR, p_batch_number VARCHAR)
RETURNS TABLE (doc_id BIGINT, doc_type inv_doc_type, doc_date DATE, status inv_doc_status,
               direction TEXT, warehouse_code VARCHAR, qty NUMERIC,
               partner_code VARCHAR, partner_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT d.doc_id, d.doc_type, d.doc_date, d.status,
           CASE WHEN l.qty_base > 0 THEN 'ENTRADA' ELSE 'SALIDA' END,
           w.code, l.qty_base, o.partner_code, bp.name
    FROM batch b
    JOIN inventory_doc_line l        ON l.batch_id = b.batch_id
    JOIN inventory_doc d             ON d.doc_id = l.doc_id
    JOIN warehouse w                 ON w.warehouse_id = l.warehouse_id
    LEFT JOIN inventory_doc_origin o ON o.doc_id = d.doc_id
    LEFT JOIN business_partner bp    ON bp.partner_code = o.partner_code
    WHERE b.item_code = p_item_code AND b.batch_number = p_batch_number
    ORDER BY d.created_at, l.line_id;
$$;

-- ---------------------------------------------------------------------
-- Q7. Clientes afectados por un lote (insumo directo para un recall)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_batch_customers(p_item_code VARCHAR, p_batch_number VARCHAR)
RETURNS TABLE (partner_code VARCHAR, partner_name VARCHAR, qty_shipped NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT t.partner_code, t.partner_name, SUM(-t.qty)
    FROM fn_trace_batch(p_item_code, p_batch_number) t
    WHERE t.direction = 'SALIDA' AND t.status = 'PUBLICADO' AND t.partner_code IS NOT NULL
    GROUP BY t.partner_code, t.partner_name
    ORDER BY 3 DESC;
$$;

-- ---------------------------------------------------------------------
-- Q8. Historial de un número de serie
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_serial_history(p_item_code VARCHAR, p_serial VARCHAR)
RETURNS TABLE (doc_id BIGINT, doc_type inv_doc_type, doc_date DATE,
               warehouse_code VARCHAR, direction TEXT, partner_code VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT d.doc_id, d.doc_type, d.doc_date, w.code,
           CASE WHEN l.qty_base > 0 THEN 'ENTRADA' ELSE 'SALIDA' END,
           o.partner_code
    FROM serial_number s
    JOIN inventory_doc_line_serial ls ON ls.serial_id = s.serial_id
    JOIN inventory_doc_line l         ON l.line_id = ls.line_id
    JOIN inventory_doc d              ON d.doc_id = l.doc_id
    JOIN warehouse w                  ON w.warehouse_id = l.warehouse_id
    LEFT JOIN inventory_doc_origin o  ON o.doc_id = d.doc_id
    WHERE s.item_code = p_item_code AND s.serial = p_serial
    ORDER BY l.line_id;
$$;
