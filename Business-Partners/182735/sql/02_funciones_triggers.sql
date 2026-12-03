-- =====================================================================
-- 02_funciones_triggers.sql - Reglas de negocio de Business Partners
-- Autor: Diego (INFERNUSRT23) - 182735
-- ---------------------------------------------------------------------
-- Reglas implementadas (BusinessPartner.md y 177301-ISA95-BP.json):
--   R1  Socio bloqueado/inactivo/fuera de vigencia no genera documentos
--   R2  Ventas solo a Clientes (C); compras solo a Proveedores (V)
--   R3  Moneda del documento = moneda del socio
--   R4  Límite de crédito: saldo + pedidos abiertos + nuevo importe
--   R5  Compras respetan MOQ y múltiplo; lead time calcula fechas
--   R6  Solo Lead -> Cliente como cambio de tipo (conserva historial)
--   R7  Material sin CoA aprobado no se libera
--   R8  Toda decisión y todo cambio quedan en bitácora (trazabilidad)
-- =====================================================================
SET search_path TO bp, public;

-- ---------------------------------------------------------------------
-- Utilidad: updated_at automático
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_set_updated_at()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_bp_updated_at
    BEFORE UPDATE ON bp.business_partners
    FOR EACH ROW EXECUTE FUNCTION bp.fn_set_updated_at();

CREATE TRIGGER trg_so_updated_at
    BEFORE UPDATE ON bp.customer_orders
    FOR EACH ROW EXECUTE FUNCTION bp.fn_set_updated_at();

-- ---------------------------------------------------------------------
-- R8. Auditoría genérica (TG_ARGV[0] = columna llave)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_audit()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_old JSONB := CASE WHEN TG_OP IN ('UPDATE', 'DELETE') THEN to_jsonb(OLD) END;
    v_new JSONB := CASE WHEN TG_OP IN ('UPDATE', 'INSERT') THEN to_jsonb(NEW) END;
BEGIN
    IF TG_OP = 'UPDATE' AND v_old = v_new THEN
        RETURN NEW;                       -- no hubo cambios reales
    END IF;
    INSERT INTO bp.audit_log (table_name, operation, record_key, old_data, new_data)
    VALUES (TG_TABLE_NAME, TG_OP,
            COALESCE(v_new ->> TG_ARGV[0], v_old ->> TG_ARGV[0]),
            v_old, v_new);
    RETURN COALESCE(NEW, OLD);
END;
$$;

CREATE TRIGGER trg_audit_bp
    AFTER INSERT OR UPDATE OR DELETE ON bp.business_partners
    FOR EACH ROW EXECUTE FUNCTION bp.fn_audit('card_code');
CREATE TRIGGER trg_audit_rules
    AFTER INSERT OR UPDATE OR DELETE ON bp.supplier_item_rules
    FOR EACH ROW EXECUTE FUNCTION bp.fn_audit('rule_id');
CREATE TRIGGER trg_audit_coa
    AFTER INSERT OR UPDATE OR DELETE ON bp.supplier_certificates
    FOR EACH ROW EXECUTE FUNCTION bp.fn_audit('coa_id');
CREATE TRIGGER trg_audit_so
    AFTER INSERT OR UPDATE OR DELETE ON bp.customer_orders
    FOR EACH ROW EXECUTE FUNCTION bp.fn_audit('customer_order_id');
CREATE TRIGGER trg_audit_po
    AFTER INSERT OR UPDATE OR DELETE ON bp.purchase_orders
    FOR EACH ROW EXECUTE FUNCTION bp.fn_audit('po_id');

-- ---------------------------------------------------------------------
-- R1-R4. Función central de elegibilidad (la usan triggers y agentes)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_check_partner_eligibility(
    p_card_code VARCHAR,
    p_doc_type  VARCHAR,                 -- 'SALES_ORDER' | 'PURCHASE_ORDER'
    p_amount    NUMERIC DEFAULT 0,
    p_currency  CHAR(3) DEFAULT NULL,
    p_on_date   DATE    DEFAULT CURRENT_DATE
)
RETURNS TABLE (is_allowed BOOLEAN, decision_reason TEXT)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_bp       bp.business_partners%ROWTYPE;
    v_open     NUMERIC(14,2);
    v_exposure NUMERIC(14,2);
BEGIN
    SELECT * INTO v_bp FROM bp.business_partners WHERE card_code = p_card_code;
    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, format('Socio %s no existe', p_card_code);
        RETURN;
    END IF;

    IF p_doc_type NOT IN ('SALES_ORDER', 'PURCHASE_ORDER') THEN
        RETURN QUERY SELECT FALSE, format('Tipo de documento %s no soportado', p_doc_type);
        RETURN;
    END IF;

    IF v_bp.status <> 'ACTIVE' THEN
        RETURN QUERY SELECT FALSE, 'Socio inactivo';
        RETURN;
    END IF;

    IF p_on_date < v_bp.valid_from OR (v_bp.valid_to IS NOT NULL AND p_on_date > v_bp.valid_to) THEN
        RETURN QUERY SELECT FALSE, 'Socio fuera de su periodo de vigencia';
        RETURN;
    END IF;

    IF v_bp.blocked_all THEN
        RETURN QUERY SELECT FALSE, 'Socio bloqueado: ' || v_bp.block_reason;
        RETURN;
    END IF;

    IF p_doc_type = 'SALES_ORDER' THEN
        IF v_bp.card_type <> 'C' THEN
            RETURN QUERY SELECT FALSE,
                format('Solo clientes (C) pueden recibir pedidos de venta; %s es tipo %s',
                       p_card_code, v_bp.card_type);
            RETURN;
        END IF;
        IF v_bp.blocked_sales THEN
            RETURN QUERY SELECT FALSE, 'Cliente bloqueado para ventas: ' || v_bp.block_reason;
            RETURN;
        END IF;
    ELSE
        IF v_bp.card_type <> 'V' THEN
            RETURN QUERY SELECT FALSE,
                format('Solo proveedores (V) pueden recibir órdenes de compra; %s es tipo %s',
                       p_card_code, v_bp.card_type);
            RETURN;
        END IF;
        IF v_bp.blocked_purchases THEN
            RETURN QUERY SELECT FALSE, 'Proveedor bloqueado para compras: ' || v_bp.block_reason;
            RETURN;
        END IF;
    END IF;

    IF p_currency IS NOT NULL AND p_currency <> v_bp.currency_code THEN
        RETURN QUERY SELECT FALSE,
            format('Moneda %s distinta a la del socio (%s)', p_currency, v_bp.currency_code);
        RETURN;
    END IF;

    IF p_doc_type = 'SALES_ORDER' THEN
        SELECT COALESCE(SUM(o.total_amount), 0) INTO v_open
        FROM bp.customer_orders o
        WHERE o.card_code = p_card_code
          AND o.order_status IN ('OPEN', 'IN_PRODUCTION');

        v_exposure := v_bp.account_balance + v_open + COALESCE(p_amount, 0);
        IF v_exposure > v_bp.credit_limit THEN
            RETURN QUERY SELECT FALSE,
                format('Límite de crédito excedido: exposición %s > límite %s (saldo %s + abiertos %s + nuevo %s)',
                       v_exposure, v_bp.credit_limit, v_bp.account_balance, v_open, COALESCE(p_amount, 0));
            RETURN;
        END IF;
    END IF;

    RETURN QUERY SELECT TRUE, 'Socio elegible';
END;
$$;

COMMENT ON FUNCTION bp.fn_check_partner_eligibility IS
    'Evalúa si un socio puede recibir un documento (bloqueo, tipo, moneda, vigencia y crédito)';

-- Versión que además deja registro de la decisión (la usan los agentes)
CREATE OR REPLACE FUNCTION bp.fn_attempt_document(
    p_card_code VARCHAR,
    p_doc_type  VARCHAR,
    p_amount    NUMERIC DEFAULT 0,
    p_currency  CHAR(3) DEFAULT NULL
)
RETURNS TABLE (is_allowed BOOLEAN, decision_reason TEXT)
LANGUAGE plpgsql AS $$
DECLARE
    v_ok  BOOLEAN;
    v_msg TEXT;
BEGIN
    SELECT e.is_allowed, e.decision_reason INTO v_ok, v_msg
    FROM bp.fn_check_partner_eligibility(p_card_code, p_doc_type, p_amount, p_currency) e;

    INSERT INTO bp.document_attempts (card_code, doc_type, amount, currency_code, decision, reason)
    VALUES (p_card_code, p_doc_type, COALESCE(p_amount, 0), p_currency,
            CASE WHEN v_ok THEN 'ALLOWED' ELSE 'REJECTED' END, left(v_msg, 200));

    RETURN QUERY SELECT v_ok, v_msg;
END;
$$;

-- ---------------------------------------------------------------------
-- R2. Integridad de tipo en tablas dependientes
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_require_partner_type()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_type CHAR(1);
BEGIN
    SELECT card_type INTO v_type FROM bp.business_partners WHERE card_code = NEW.card_code;
    IF v_type IS DISTINCT FROM TG_ARGV[0] THEN
        RAISE EXCEPTION 'La tabla % requiere un socio tipo %, pero % es tipo %',
            TG_TABLE_NAME, TG_ARGV[0], NEW.card_code, COALESCE(v_type, '?')
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_rules_supplier_only
    BEFORE INSERT OR UPDATE OF card_code ON bp.supplier_item_rules
    FOR EACH ROW EXECUTE FUNCTION bp.fn_require_partner_type('V');

CREATE TRIGGER trg_specs_customer_only
    BEFORE INSERT OR UPDATE OF card_code ON bp.customer_packaging_specs
    FOR EACH ROW EXECUTE FUNCTION bp.fn_require_partner_type('C');

-- ---------------------------------------------------------------------
-- R6. Cambio de tipo: únicamente Lead -> Cliente
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_guard_card_type()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.card_type <> OLD.card_type THEN
        IF NOT (OLD.card_type = 'L' AND NEW.card_type = 'C') THEN
            RAISE EXCEPTION 'Cambio de tipo % -> % no permitido para %; solo Lead -> Cliente',
                OLD.card_type, NEW.card_type, OLD.card_code
                USING ERRCODE = 'check_violation';
        END IF;
        NEW.converted_at := now();
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_bp_guard_type
    BEFORE UPDATE OF card_type ON bp.business_partners
    FOR EACH ROW EXECUTE FUNCTION bp.fn_guard_card_type();

CREATE OR REPLACE PROCEDURE bp.sp_convert_lead(
    p_card_code    VARCHAR,
    p_group_code   SMALLINT,
    p_credit_limit NUMERIC,
    p_terms_code   VARCHAR
)
LANGUAGE plpgsql AS $$
DECLARE
    v_type   CHAR(1);
    v_status VARCHAR(10);
BEGIN
    SELECT card_type, status INTO v_type, v_status
    FROM bp.business_partners WHERE card_code = p_card_code FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Socio % no existe', p_card_code;
    ELSIF v_type <> 'L' THEN
        RAISE EXCEPTION 'Solo se convierten prospectos (L); % es tipo %', p_card_code, v_type;
    ELSIF v_status <> 'ACTIVE' THEN
        RAISE EXCEPTION 'El prospecto % está inactivo', p_card_code;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM bp.partner_groups
                   WHERE group_code = p_group_code AND applies_to = 'C') THEN
        RAISE EXCEPTION 'El grupo % no es un grupo de clientes', p_group_code;
    END IF;

    -- Direcciones, contactos y auditoría se conservan: solo cambia el tipo
    UPDATE bp.business_partners
       SET card_type    = 'C',
           group_code   = p_group_code,
           credit_limit = p_credit_limit,
           terms_code   = p_terms_code
     WHERE card_code = p_card_code;
END;
$$;

-- ---------------------------------------------------------------------
-- R1-R4 aplicados a pedidos de cliente (defensa en la propia BD)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_guard_customer_order()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_ok  BOOLEAN;
    v_msg TEXT;
BEGIN
    SELECT e.is_allowed, e.decision_reason INTO v_ok, v_msg
    FROM bp.fn_check_partner_eligibility(NEW.card_code, 'SALES_ORDER', 0,
                                         NEW.currency_code, NEW.order_date) e;
    IF NOT v_ok THEN
        RAISE EXCEPTION 'Pedido % rechazado: %', NEW.customer_order_id, v_msg
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_so_guard
    BEFORE INSERT ON bp.customer_orders
    FOR EACH ROW EXECUTE FUNCTION bp.fn_guard_customer_order();

CREATE OR REPLACE FUNCTION bp.fn_guard_order_line()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_order bp.customer_orders%ROWTYPE;
    v_delta NUMERIC(14,2);
    v_ok    BOOLEAN;
    v_msg   TEXT;
BEGIN
    SELECT * INTO v_order FROM bp.customer_orders
    WHERE customer_order_id = NEW.customer_order_id;

    IF v_order.order_status <> 'OPEN' THEN
        RAISE EXCEPTION 'El pedido % está en estado % y ya no admite cambios',
            NEW.customer_order_id, v_order.order_status
            USING ERRCODE = 'check_violation';
    END IF;

    -- line_total es columna generada: en BEFORE aún no está calculada
    v_delta := NEW.quantity * NEW.unit_price;
    IF TG_OP = 'UPDATE' THEN
        v_delta := v_delta - OLD.quantity * OLD.unit_price;
    END IF;

    IF v_delta > 0 THEN
        SELECT e.is_allowed, e.decision_reason INTO v_ok, v_msg
        FROM bp.fn_check_partner_eligibility(v_order.card_code, 'SALES_ORDER', v_delta,
                                             v_order.currency_code) e;
        IF NOT v_ok THEN
            RAISE EXCEPTION 'Línea % del pedido % rechazada: %',
                NEW.line_no, NEW.customer_order_id, v_msg
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_sol_guard
    BEFORE INSERT OR UPDATE OF quantity, unit_price ON bp.customer_order_lines
    FOR EACH ROW EXECUTE FUNCTION bp.fn_guard_order_line();

-- Total del pedido siempre consistente con sus líneas
CREATE OR REPLACE FUNCTION bp.fn_recalc_order_total()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_id VARCHAR(20) := COALESCE(NEW.customer_order_id, OLD.customer_order_id);
BEGIN
    UPDATE bp.customer_orders o
       SET total_amount = (SELECT COALESCE(SUM(l.line_total), 0)
                           FROM bp.customer_order_lines l
                           WHERE l.customer_order_id = v_id)
     WHERE o.customer_order_id = v_id;
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_sol_recalc
    AFTER INSERT OR UPDATE OR DELETE ON bp.customer_order_lines
    FOR EACH ROW EXECUTE FUNCTION bp.fn_recalc_order_total();

-- ---------------------------------------------------------------------
-- R1, R3, R5 aplicados a órdenes de compra
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_guard_purchase_order()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_rule bp.supplier_item_rules%ROWTYPE;
    v_ok   BOOLEAN;
    v_msg  TEXT;
BEGIN
    SELECT * INTO v_rule FROM bp.supplier_item_rules
    WHERE card_code = NEW.card_code AND item_code = NEW.item_code;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El proveedor % no tiene regla de compra para %',
            NEW.card_code, NEW.item_code USING ERRCODE = 'foreign_key_violation';
    END IF;

    -- Herencia de condiciones del acuerdo (precio y moneda)
    NEW.unit_price    := COALESCE(NEW.unit_price, v_rule.unit_price);
    NEW.currency_code := COALESCE(NEW.currency_code, v_rule.currency_code);

    SELECT e.is_allowed, e.decision_reason INTO v_ok, v_msg
    FROM bp.fn_check_partner_eligibility(NEW.card_code, 'PURCHASE_ORDER',
                                         NEW.quantity * NEW.unit_price,
                                         NEW.currency_code, NEW.order_date) e;
    IF NOT v_ok THEN
        RAISE EXCEPTION 'Orden de compra rechazada: %', v_msg
            USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.quantity < v_rule.moq THEN
        RAISE EXCEPTION 'Cantidad % menor al MOQ % de % para %',
            NEW.quantity, v_rule.moq, NEW.card_code, NEW.item_code
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.quantity % v_rule.order_multiple <> 0 THEN
        RAISE EXCEPTION 'Cantidad % no es múltiplo de % (%/%)',
            NEW.quantity, v_rule.order_multiple, NEW.card_code, NEW.item_code
            USING ERRCODE = 'check_violation';
    END IF;

    -- Fecha esperada = liberación + lead time del proveedor
    NEW.expected_delivery := COALESCE(NEW.expected_delivery,
                                      NEW.planned_release_date + v_rule.lead_time_days);
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_po_guard
    BEFORE INSERT ON bp.purchase_orders
    FOR EACH ROW EXECUTE FUNCTION bp.fn_guard_purchase_order();

-- ---------------------------------------------------------------------
-- R5. Sugerencia de compra para el agente MRP (BP-SUPP-01 / BP-SUPP-02)
--     Elige el proveedor preferente elegible; si está bloqueado, el
--     alternativo con menor lead time y precio. Ajusta a MOQ y múltiplo.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_suggest_purchase(
    p_item_code    VARCHAR,
    p_required_qty INTEGER,
    p_need_date    DATE
)
RETURNS TABLE (
    card_code         VARCHAR,
    card_name         VARCHAR,
    is_preferred      BOOLEAN,
    suggested_qty     INTEGER,
    release_date      DATE,
    expected_delivery DATE,
    unit_price        NUMERIC,
    currency_code     CHAR(3),
    total_amount      NUMERIC,
    selection_reason  TEXT
)
LANGUAGE sql STABLE AS $$
    WITH candidates AS (
        SELECT r.*, p.card_name AS bp_name,
               (CEIL(GREATEST(p_required_qty, r.moq)::NUMERIC / r.order_multiple)
                    * r.order_multiple)::INTEGER AS adj_qty
        FROM bp.supplier_item_rules r
        JOIN bp.business_partners p ON p.card_code = r.card_code
        CROSS JOIN LATERAL bp.fn_check_partner_eligibility(
                    r.card_code, 'PURCHASE_ORDER', 0, r.currency_code) e
        WHERE r.item_code = p_item_code
          AND e.is_allowed
    ),
    preferred_status AS (
        SELECT r.card_code AS pref_code, e.decision_reason AS pref_reason
        FROM bp.supplier_item_rules r
        CROSS JOIN LATERAL bp.fn_check_partner_eligibility(
                    r.card_code, 'PURCHASE_ORDER', 0, r.currency_code) e
        WHERE r.item_code = p_item_code AND r.is_preferred
    )
    SELECT c.card_code, c.bp_name, c.is_preferred, c.adj_qty,
           p_need_date - c.lead_time_days,
           p_need_date,
           c.unit_price, c.currency_code,
           c.adj_qty * c.unit_price,
           CASE
               WHEN c.is_preferred THEN 'Proveedor preferente'
               WHEN ps.pref_code IS NULL THEN 'Sin proveedor preferente; se elige el alternativo más rápido'
               ELSE format('Alternativo: el preferente %s no es elegible (%s)', ps.pref_code, ps.pref_reason)
           END
           || CASE WHEN p_need_date - c.lead_time_days < CURRENT_DATE
                   THEN ' | URGENTE: la fecha de liberación ya pasó' ELSE '' END
    FROM candidates c
    LEFT JOIN preferred_status ps ON TRUE
    ORDER BY c.is_preferred DESC, c.lead_time_days, c.unit_price
    LIMIT 1;
$$;

-- Convierte una necesidad del MRP en orden de compra vinculada al CardCode
CREATE OR REPLACE FUNCTION bp.fn_create_po_from_mrp(
    p_item_code    VARCHAR,
    p_required_qty INTEGER,
    p_need_date    DATE,
    p_mrp_id       INTEGER DEFAULT NULL
)
RETURNS INTEGER LANGUAGE plpgsql AS $$
DECLARE
    v_s     RECORD;
    v_po_id INTEGER;
BEGIN
    SELECT * INTO v_s FROM bp.fn_suggest_purchase(p_item_code, p_required_qty, p_need_date);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No hay proveedor elegible para %', p_item_code
            USING ERRCODE = 'no_data_found';
    END IF;

    INSERT INTO bp.purchase_orders (card_code, item_code, quantity, unit_price, currency_code,
                                    planned_release_date, expected_delivery, source,
                                    mrp_recommendation_id)
    VALUES (v_s.card_code, p_item_code, v_s.suggested_qty, v_s.unit_price, v_s.currency_code,
            v_s.release_date, v_s.expected_delivery, 'MRP', p_mrp_id)
    RETURNING po_id INTO v_po_id;

    INSERT INTO bp.document_attempts (card_code, doc_type, amount, currency_code, decision, reason)
    VALUES (v_s.card_code, 'PURCHASE_ORDER', v_s.total_amount, v_s.currency_code, 'ALLOWED',
            left(format('OC %s generada por MRP: %s', v_po_id, v_s.selection_reason), 200));
    RETURN v_po_id;
END;
$$;

-- ---------------------------------------------------------------------
-- R7. Liberación de material condicionada al CoA (BP-SUPP-03)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION bp.fn_is_lot_released(
    p_card_code VARCHAR, p_item_code VARCHAR, p_lot VARCHAR
)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
    SELECT CASE
        WHEN NOT r.requires_coa THEN TRUE
        ELSE EXISTS (SELECT 1 FROM bp.supplier_certificates c
                     WHERE c.card_code = p_card_code
                       AND c.item_code = p_item_code
                       AND c.lot_number = p_lot
                       AND c.coa_status = 'APPROVED')
    END
    FROM bp.supplier_item_rules r
    WHERE r.card_code = p_card_code AND r.item_code = p_item_code;
$$;
