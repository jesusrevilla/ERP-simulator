-- =====================================================================
-- 03_indices_vistas.sql - Índices de optimización y vistas para agentes
-- Autor: Diego (INFERNUSRT23) - 182735
-- =====================================================================
SET search_path TO bp, public;

-- ---------------------------------------------------------------------
-- Índices (PostgreSQL no indexa automáticamente las llaves foráneas)
-- ---------------------------------------------------------------------
CREATE INDEX ix_bp_type_status      ON bp.business_partners (card_type, status);
CREATE INDEX ix_bp_blocked          ON bp.business_partners (card_code)
    WHERE blocked_all OR blocked_sales OR blocked_purchases;          -- parcial
CREATE INDEX ix_addr_card           ON bp.partner_addresses (card_code);
CREATE INDEX ix_contact_card        ON bp.partner_contacts (card_code);
CREATE INDEX ix_rules_item          ON bp.supplier_item_rules (item_code, is_preferred DESC, lead_time_days);
CREATE INDEX ix_coa_pending         ON bp.supplier_certificates (card_code, item_code)
    WHERE coa_status = 'PENDING';                                     -- parcial
CREATE INDEX ix_po_card_status      ON bp.purchase_orders (card_code, po_status);
CREATE INDEX ix_po_item             ON bp.purchase_orders (item_code);
CREATE INDEX ix_so_card_open        ON bp.customer_orders (card_code)
    INCLUDE (total_amount)
    WHERE order_status IN ('OPEN', 'IN_PRODUCTION');                  -- cubre la regla de crédito
CREATE INDEX ix_so_window           ON bp.customer_orders (delivery_window_end)
    WHERE order_status NOT IN ('DELIVERED', 'CANCELLED');
CREATE INDEX ix_attempts_card_time  ON bp.document_attempts (card_code, attempted_at DESC);
CREATE INDEX ix_audit_key           ON bp.audit_log (table_name, record_key, changed_at DESC);

-- ---------------------------------------------------------------------
-- V1. Estado operativo de cada socio (¿puede vender / comprar?)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW bp.vw_partner_status AS
SELECT p.card_code,
       p.card_name,
       p.card_type,
       g.group_name,
       p.status,
       p.currency_code,
       s.is_allowed      AS can_sell_to,
       s.decision_reason AS sales_reason,
       b.is_allowed      AS can_buy_from,
       b.decision_reason AS purchase_reason
FROM bp.business_partners p
JOIN bp.partner_groups g ON g.group_code = p.group_code
CROSS JOIN LATERAL bp.fn_check_partner_eligibility(p.card_code, 'SALES_ORDER', 0) s
CROSS JOIN LATERAL bp.fn_check_partner_eligibility(p.card_code, 'PURCHASE_ORDER', 0) b;

-- ---------------------------------------------------------------------
-- V2. Exposición de crédito de clientes
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW bp.vw_customer_credit_exposure AS
SELECT p.card_code,
       p.card_name,
       p.currency_code,
       p.credit_limit,
       p.account_balance,
       COALESCE(o.open_amount, 0)                                   AS open_orders,
       p.account_balance + COALESCE(o.open_amount, 0)               AS exposure,
       p.credit_limit - p.account_balance - COALESCE(o.open_amount, 0) AS available_credit,
       CASE WHEN p.credit_limit = 0 THEN NULL
            ELSE ROUND(100 * (p.account_balance + COALESCE(o.open_amount, 0)) / p.credit_limit, 1)
       END                                                          AS pct_used
FROM bp.business_partners p
LEFT JOIN (SELECT card_code, SUM(total_amount) AS open_amount
           FROM bp.customer_orders
           WHERE order_status IN ('OPEN', 'IN_PRODUCTION')
           GROUP BY card_code) o ON o.card_code = p.card_code
WHERE p.card_type = 'C';

-- ---------------------------------------------------------------------
-- V3. Scorecard de proveedores: puntualidad + calidad (CoA)
--     score = 60% entregas a tiempo + 40% CoA aprobados
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW bp.vw_supplier_scorecard AS
WITH deliveries AS (
    SELECT card_code,
           COUNT(*)                                                     AS received_pos,
           COUNT(*) FILTER (WHERE received_date <= expected_delivery)   AS on_time_pos,
           ROUND(AVG(GREATEST(received_date - expected_delivery, 0)), 1) AS avg_delay_days
    FROM bp.purchase_orders
    WHERE po_status = 'RECEIVED'
    GROUP BY card_code
),
quality AS (
    SELECT card_code,
           COUNT(*) FILTER (WHERE coa_status <> 'PENDING')  AS reviewed_coa,
           COUNT(*) FILTER (WHERE coa_status = 'APPROVED')  AS approved_coa,
           COUNT(*) FILTER (WHERE coa_status = 'PENDING')   AS pending_coa
    FROM bp.supplier_certificates
    GROUP BY card_code
)
SELECT p.card_code,
       p.card_name,
       p.status,
       (p.blocked_all OR p.blocked_purchases)                                   AS is_blocked,
       COALESCE(d.received_pos, 0)                                              AS received_pos,
       ROUND(100.0 * d.on_time_pos / NULLIF(d.received_pos, 0), 1)              AS on_time_pct,
       COALESCE(d.avg_delay_days, 0)                                            AS avg_delay_days,
       ROUND(100.0 * q.approved_coa / NULLIF(q.reviewed_coa, 0), 1)             AS coa_approval_pct,
       COALESCE(q.pending_coa, 0)                                               AS pending_coa,
       ROUND(0.6 * COALESCE(100.0 * d.on_time_pos / NULLIF(d.received_pos, 0), 0)
           + 0.4 * COALESCE(100.0 * q.approved_coa / NULLIF(q.reviewed_coa, 0), 0), 1) AS supplier_score
FROM bp.business_partners p
LEFT JOIN deliveries d ON d.card_code = p.card_code
LEFT JOIN quality    q ON q.card_code = p.card_code
WHERE p.card_type = 'V';

-- ---------------------------------------------------------------------
-- V4. Proveedor preferente por artículo y su disponibilidad real
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW bp.vw_item_sourcing AS
SELECT r.item_code,
       COUNT(*)                                          AS suppliers_total,
       COUNT(*) FILTER (WHERE e.is_allowed)              AS suppliers_eligible,
       MAX(r.card_code) FILTER (WHERE r.is_preferred)    AS preferred_supplier,
       BOOL_OR(r.is_preferred AND e.is_allowed)          AS preferred_available,
       CASE
           WHEN COUNT(*) FILTER (WHERE e.is_allowed) = 0 THEN 'SIN_ABASTO'
           WHEN COUNT(*) FILTER (WHERE e.is_allowed) = 1 THEN 'FUENTE_UNICA'
           ELSE 'MULTIFUENTE'
       END                                               AS sourcing_risk
FROM bp.supplier_item_rules r
CROSS JOIN LATERAL bp.fn_check_partner_eligibility(r.card_code, 'PURCHASE_ORDER', 0, r.currency_code) e
GROUP BY r.item_code;

-- ---------------------------------------------------------------------
-- V5. Pedidos de cliente abiertos y riesgo de entrega
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW bp.vw_open_orders_delivery AS
SELECT o.customer_order_id,
       o.card_code,
       p.card_name,
       o.order_status,
       o.delivery_window_start,
       o.delivery_window_end,
       o.total_amount,
       o.currency_code,
       o.delivery_window_end - CURRENT_DATE AS days_to_window_end,
       CASE
           WHEN o.delivery_window_end < CURRENT_DATE          THEN 'VENCIDO'
           WHEN o.delivery_window_end - CURRENT_DATE <= 7     THEN 'EN_RIESGO'
           ELSE 'A_TIEMPO'
       END AS delivery_risk
FROM bp.customer_orders o
JOIN bp.business_partners p ON p.card_code = o.card_code
WHERE o.order_status NOT IN ('DELIVERED', 'CANCELLED');

-- ---------------------------------------------------------------------
-- V6. Lotes retenidos por falta de CoA aprobado
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW bp.vw_lots_on_hold AS
SELECT c.card_code, p.card_name, c.item_code, c.lot_number,
       c.coa_status, c.issued_at, CURRENT_DATE - c.issued_at AS days_waiting
FROM bp.supplier_certificates c
JOIN bp.business_partners p ON p.card_code = c.card_code
WHERE c.coa_status <> 'APPROVED';
