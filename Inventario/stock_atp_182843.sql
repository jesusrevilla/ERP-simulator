-- =====================================================================
-- MÓDULO DE INVENTARIO ERP - Secciones 5 y 6 del esquema `erp` + RN01 (ATP)
-- Componente "Integrante 4" del plan de trabajo, asignado a 182843 en la
-- integración final: existencias, socios de negocio, órdenes de compra /
-- pedidos de venta y disponibilidad ATP. Parte de las secciones 5-6 del
-- schema completo del equipo, con dos correcciones:
--   * calcular_atp leía los contadores on_order / committed que nada
--     actualizaba (PU01 daba 10 en vez de 12). Ahora calcula desde las
--     órdenes abiertas, igual que v_atp, y los contadores se eliminan.
--   * PF01: advertencia de backorder al guardar una línea de pedido.
-- Requiere: secciones 0-4 (tablas_item_182679.sql, warehouse_locations_178823.sql)
-- =====================================================================
SET search_path = erp, public;

-- ---------------------------------------------------------------------
-- 5. STOCK ACTUAL (por artículo / almacén / ubicación y por lote)
--    Lo actualiza sp_post_inventory_movement (182134); es la fila que se
--    bloquea con FOR UPDATE (ID02). CHECK on_hand >= 0 es la red de seguridad.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS item_stock (
    stock_id      BIGSERIAL PRIMARY KEY,
    item_code     VARCHAR(50) NOT NULL REFERENCES item(item_code),
    warehouse_id  INT NOT NULL REFERENCES warehouse(warehouse_id),
    bin_id        INT REFERENCES bin_location(bin_id),
    on_hand       NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (on_hand >= 0),   -- stock físico
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- bin_id puede ser NULL, por eso el índice único usa COALESCE
CREATE UNIQUE INDEX IF NOT EXISTS ux_item_stock
    ON item_stock (item_code, warehouse_id, COALESCE(bin_id, 0));

CREATE TABLE IF NOT EXISTS batch_stock (
    batch_id      BIGINT NOT NULL REFERENCES batch(batch_id),
    warehouse_id  INT NOT NULL REFERENCES warehouse(warehouse_id),
    qty           NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (qty >= 0),
    PRIMARY KEY (batch_id, warehouse_id)
);

-- ---------------------------------------------------------------------
-- 6. SOCIOS DE NEGOCIO Y DOCUMENTOS DE COMPRA / VENTA (insumo del ATP)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS business_partner (
    partner_code  VARCHAR(30) PRIMARY KEY,
    name          VARCHAR(150) NOT NULL,
    is_customer   BOOLEAN NOT NULL DEFAULT FALSE,
    is_supplier   BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT ck_partner_role CHECK (is_customer OR is_supplier)
);

CREATE TABLE IF NOT EXISTS purchase_order (
    po_id         BIGSERIAL PRIMARY KEY,
    supplier_code VARCHAR(30) NOT NULL REFERENCES business_partner(partner_code),
    doc_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    expected_date DATE,
    status        order_status NOT NULL DEFAULT 'ABIERTA'
);
CREATE TABLE IF NOT EXISTS purchase_order_line (
    po_id         BIGINT NOT NULL REFERENCES purchase_order(po_id),
    line_no       INT NOT NULL,
    item_code     VARCHAR(50) NOT NULL REFERENCES item(item_code),
    warehouse_id  INT NOT NULL REFERENCES warehouse(warehouse_id),
    qty           NUMERIC(19,6) NOT NULL CHECK (qty > 0),
    qty_received  NUMERIC(19,6) NOT NULL DEFAULT 0,
    unit_price    NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    qty_pending   NUMERIC(19,6) GENERATED ALWAYS AS (qty - qty_received) STORED,
    PRIMARY KEY (po_id, line_no),
    CHECK (qty_received >= 0 AND qty_received <= qty)
);
CREATE INDEX IF NOT EXISTS ix_pol_item ON purchase_order_line (item_code, warehouse_id);

CREATE TABLE IF NOT EXISTS sales_order (
    so_id         BIGSERIAL PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL REFERENCES business_partner(partner_code),
    price_list_id INT,                                  -- FK la agrega pricing_181884.sql
    doc_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    status        order_status NOT NULL DEFAULT 'ABIERTA'
);
CREATE TABLE IF NOT EXISTS sales_order_line (
    so_id         BIGINT NOT NULL REFERENCES sales_order(so_id),
    line_no       INT NOT NULL,
    item_code     VARCHAR(50) NOT NULL REFERENCES item(item_code),
    warehouse_id  INT NOT NULL REFERENCES warehouse(warehouse_id),
    qty           NUMERIC(19,6) NOT NULL CHECK (qty > 0),
    qty_delivered NUMERIC(19,6) NOT NULL DEFAULT 0,
    unit_price    NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    is_backorder  BOOLEAN NOT NULL DEFAULT FALSE,       -- PF01
    qty_pending   NUMERIC(19,6) GENERATED ALWAYS AS (qty - qty_delivered) STORED,
    PRIMARY KEY (so_id, line_no),
    CHECK (qty_delivered >= 0 AND qty_delivered <= qty)
);
CREATE INDEX IF NOT EXISTS ix_sol_item ON sales_order_line (item_code, warehouse_id);

-- Una OC solo con proveedores y un pedido solo con clientes
CREATE OR REPLACE FUNCTION trg_check_partner_role() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'purchase_order' THEN
        IF NOT EXISTS (SELECT 1 FROM business_partner WHERE partner_code = NEW.supplier_code AND is_supplier) THEN
            RAISE EXCEPTION 'InvalidPartnerRole: % no es proveedor', NEW.supplier_code USING ERRCODE = 'P0001';
        END IF;
    ELSIF NOT EXISTS (SELECT 1 FROM business_partner WHERE partner_code = NEW.customer_code AND is_customer) THEN
        RAISE EXCEPTION 'InvalidPartnerRole: % no es cliente', NEW.customer_code USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_po_partner_role ON purchase_order;
CREATE TRIGGER trg_po_partner_role BEFORE INSERT OR UPDATE OF supplier_code ON purchase_order
    FOR EACH ROW EXECUTE FUNCTION trg_check_partner_role();
DROP TRIGGER IF EXISTS trg_so_partner_role ON sales_order;
CREATE TRIGGER trg_so_partner_role BEFORE INSERT OR UPDATE OF customer_code ON sales_order
    FOR EACH ROW EXECUTE FUNCTION trg_check_partner_role();

-- ---------------------------------------------------------------------
-- RN01: ATP = Stock físico + Pedido en OC abiertas - Comprometido en PV abiertos
-- Una sola fuente de verdad: función y vista calculan lo mismo.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION calcular_atp(p_item_code VARCHAR, p_warehouse_id INT DEFAULT NULL)
RETURNS NUMERIC(19,6)
LANGUAGE sql STABLE AS $$
    SELECT COALESCE((SELECT SUM(s.on_hand) FROM item_stock s
                      WHERE s.item_code = p_item_code
                        AND (p_warehouse_id IS NULL OR s.warehouse_id = p_warehouse_id)), 0)
         + COALESCE((SELECT SUM(l.qty_pending) FROM purchase_order_line l
                       JOIN purchase_order h USING (po_id)
                      WHERE h.status = 'ABIERTA' AND l.item_code = p_item_code
                        AND (p_warehouse_id IS NULL OR l.warehouse_id = p_warehouse_id)), 0)
         - COALESCE((SELECT SUM(l.qty_pending) FROM sales_order_line l
                       JOIN sales_order h USING (so_id)
                      WHERE h.status = 'ABIERTA' AND l.item_code = p_item_code
                        AND (p_warehouse_id IS NULL OR l.warehouse_id = p_warehouse_id)), 0);
$$;

-- Disponibilidad por artículo y almacén
CREATE OR REPLACE VIEW v_atp AS
WITH keys AS (
    SELECT item_code, warehouse_id FROM item_stock
    UNION SELECT item_code, warehouse_id FROM purchase_order_line
    UNION SELECT item_code, warehouse_id FROM sales_order_line
)
SELECT k.item_code, w.code AS warehouse_code, k.warehouse_id,
       COALESCE(s.on_hand, 0)      AS stock_fisico,
       COALESCE(po.pedido, 0)      AS pedido_oc,
       COALESCE(so.comprometido, 0) AS comprometido_pv,
       COALESCE(s.on_hand, 0) + COALESCE(po.pedido, 0) - COALESCE(so.comprometido, 0) AS atp
FROM keys k
JOIN item i      ON i.item_code = k.item_code AND i.is_inventory_item
JOIN warehouse w ON w.warehouse_id = k.warehouse_id
LEFT JOIN (SELECT item_code, warehouse_id, SUM(on_hand) AS on_hand
             FROM item_stock GROUP BY 1, 2) s
       ON s.item_code = k.item_code AND s.warehouse_id = k.warehouse_id
LEFT JOIN (SELECT l.item_code, l.warehouse_id, SUM(l.qty_pending) AS pedido
             FROM purchase_order_line l JOIN purchase_order h USING (po_id)
            WHERE h.status = 'ABIERTA' GROUP BY 1, 2) po
       ON po.item_code = k.item_code AND po.warehouse_id = k.warehouse_id
LEFT JOIN (SELECT l.item_code, l.warehouse_id, SUM(l.qty_pending) AS comprometido
             FROM sales_order_line l JOIN sales_order h USING (so_id)
            WHERE h.status = 'ABIERTA' GROUP BY 1, 2) so
       ON so.item_code = k.item_code AND so.warehouse_id = k.warehouse_id;

-- ---------------------------------------------------------------------
-- PF01: al guardar una línea de pedido de venta
--   ATP >= cantidad y stock físico < cantidad -> se guarda con backorder + WARNING
--   ATP <  cantidad                           -> se rechaza (InsufficientATP)
-- El ATP se evalúa antes de insertar la línea, así que aún no la incluye.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_sales_line_atp() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_atp     NUMERIC;
    v_on_hand NUMERIC;
    v_needed  NUMERIC := NEW.qty - NEW.qty_delivered;
BEGIN
    IF v_needed <= 0 OR NOT EXISTS (SELECT 1 FROM sales_order
                                     WHERE so_id = NEW.so_id AND status = 'ABIERTA') THEN
        RETURN NEW;
    END IF;
    IF NOT (SELECT is_inventory_item FROM item WHERE item_code = NEW.item_code) THEN
        RETURN NEW;                      -- servicios: no hay disponibilidad que validar
    END IF;

    v_atp := calcular_atp(NEW.item_code, NEW.warehouse_id);
    SELECT COALESCE(SUM(on_hand), 0) INTO v_on_hand
      FROM item_stock WHERE item_code = NEW.item_code AND warehouse_id = NEW.warehouse_id;

    IF v_atp < v_needed THEN
        RAISE EXCEPTION 'InsufficientATP: % solicitadas de %, ATP disponible %', v_needed, NEW.item_code, v_atp
              USING ERRCODE = 'P0001';
    END IF;
    NEW.is_backorder := v_on_hand < v_needed;
    IF NEW.is_backorder THEN
        RAISE WARNING 'Backorder: % tiene % en stock físico; % se surtirán de órdenes de compra abiertas (ATP %)',
              NEW.item_code, v_on_hand, v_needed - v_on_hand, v_atp;
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_sales_line_atp ON sales_order_line;
CREATE TRIGGER trg_sales_line_atp
    BEFORE INSERT ON sales_order_line
    FOR EACH ROW EXECUTE FUNCTION trg_sales_line_atp();
