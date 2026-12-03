-- =====================================================================
-- Proyecto Integrador ERP Inteligente - Business Partners
-- Componente: Esquema relacional de Socios de Negocio y reglas de
--             abastecimiento para los agentes MRP / Ventas
-- Autor:      Diego (INFERNUSRT23) - 182735
-- Motor:      PostgreSQL 14+ (probado en 16)
-- Archivo:    01_esquema.sql  -> catálogos, tablas y restricciones
-- ---------------------------------------------------------------------
-- Atiende la retroalimentación del profesor (sql/retroalimentacion_BP.md):
--   * Proveedores: LeadTimeDays, MOQ, OrderMultiple, PreferredVendorFlag, CoA
--   * Clientes:    CustomerOrderID, DeliveryWindow, OrderStatus, empaque
--   * Reglas:      estatus inactivo/bloqueado y trazabilidad documental
-- Todo vive en el esquema "bp" para no chocar con tablas de otros equipos
-- (materials, inventory, sales_orders, etc. del esquema public).
-- =====================================================================

DROP SCHEMA IF EXISTS bp CASCADE;
CREATE SCHEMA bp;
COMMENT ON SCHEMA bp IS 'Business Partners (socios de negocio) - 182735';

SET search_path TO bp, public;

-- ---------------------------------------------------------------------
-- 1. Catálogos maestros
-- ---------------------------------------------------------------------
CREATE TABLE bp.currencies (
    currency_code CHAR(3)     PRIMARY KEY CHECK (currency_code ~ '^[A-Z]{3}$'),
    currency_name VARCHAR(40) NOT NULL,
    is_local      BOOLEAN     NOT NULL DEFAULT FALSE
);
-- Solo puede existir una moneda local
CREATE UNIQUE INDEX ux_currencies_one_local ON bp.currencies (is_local) WHERE is_local;

CREATE TABLE bp.exchange_rates (
    currency_code CHAR(3)       NOT NULL REFERENCES bp.currencies (currency_code),
    rate_date     DATE          NOT NULL,
    rate_to_local NUMERIC(12,6) NOT NULL CHECK (rate_to_local > 0),
    PRIMARY KEY (currency_code, rate_date)
);

CREATE TABLE bp.payment_terms (
    terms_code  VARCHAR(10) PRIMARY KEY,
    description VARCHAR(60) NOT NULL,
    net_days    SMALLINT    NOT NULL CHECK (net_days BETWEEN 0 AND 365)
);

CREATE TABLE bp.partner_groups (
    group_code SMALLINT    PRIMARY KEY,
    group_name VARCHAR(60) NOT NULL UNIQUE,
    applies_to CHAR(1)     NOT NULL CHECK (applies_to IN ('C', 'V', 'L'))
);

-- ---------------------------------------------------------------------
-- 2. Dato maestro del socio de negocio (equivalente a OCRD en SAP B1)
-- ---------------------------------------------------------------------
CREATE TABLE bp.business_partners (
    card_code         VARCHAR(20)   PRIMARY KEY
                      CHECK (card_code ~ '^BP-[CVL]-[0-9]{3,}$'),
    card_name         VARCHAR(120)  NOT NULL CHECK (length(trim(card_name)) > 0),
    commercial_name   VARCHAR(120),
    card_type         CHAR(1)       NOT NULL CHECK (card_type IN ('C', 'V', 'L')),
    group_code        SMALLINT      NOT NULL REFERENCES bp.partner_groups (group_code),
    tax_id            VARCHAR(13)   NOT NULL
                      -- RFC mexicano: 3 (moral) o 4 (física) letras + fecha AAMMDD + homoclave
                      CHECK (tax_id ~ '^[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}$'),
    currency_code     CHAR(3)       NOT NULL REFERENCES bp.currencies (currency_code),
    terms_code        VARCHAR(10)   NOT NULL REFERENCES bp.payment_terms (terms_code),
    credit_limit      NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (credit_limit >= 0),
    account_balance   NUMERIC(14,2) NOT NULL DEFAULT 0,
    status            VARCHAR(10)   NOT NULL DEFAULT 'ACTIVE'
                      CHECK (status IN ('ACTIVE', 'INACTIVE')),
    blocked_all       BOOLEAN       NOT NULL DEFAULT FALSE,
    blocked_sales     BOOLEAN       NOT NULL DEFAULT FALSE,
    blocked_purchases BOOLEAN       NOT NULL DEFAULT FALSE,
    block_reason      VARCHAR(200),
    valid_from        DATE          NOT NULL DEFAULT CURRENT_DATE,
    valid_to          DATE,
    website           VARCHAR(120),
    converted_at      TIMESTAMPTZ,              -- fecha de conversión Lead -> Cliente
    created_at        TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ   NOT NULL DEFAULT now(),

    -- Un mismo RFC no se repite dentro del mismo tipo de socio
    CONSTRAINT uq_bp_tax_id_type UNIQUE (tax_id, card_type),
    -- Un prospecto (Lead) no puede tener crédito: aún no compra
    CONSTRAINT ck_bp_lead_without_credit CHECK (card_type <> 'L' OR credit_limit = 0),
    -- Todo bloqueo debe justificarse (trazabilidad)
    CONSTRAINT ck_bp_block_reason CHECK (
        NOT (blocked_all OR blocked_sales OR blocked_purchases)
        OR (block_reason IS NOT NULL AND length(trim(block_reason)) > 0)
    ),
    CONSTRAINT ck_bp_validity CHECK (valid_to IS NULL OR valid_to >= valid_from)
);
COMMENT ON TABLE bp.business_partners IS
    'Dato maestro de socios: C=Cliente, V=Proveedor, L=Prospecto (OCRD SAP B1)';

-- Direcciones fiscales (BILL_TO) y de entrega (SHIP_TO)
CREATE TABLE bp.partner_addresses (
    address_id   SERIAL       PRIMARY KEY,
    card_code    VARCHAR(20)  NOT NULL REFERENCES bp.business_partners (card_code) ON DELETE CASCADE,
    address_type VARCHAR(8)   NOT NULL CHECK (address_type IN ('BILL_TO', 'SHIP_TO')),
    street       VARCHAR(150) NOT NULL,
    city         VARCHAR(80)  NOT NULL,
    state        VARCHAR(40)  NOT NULL,
    postal_code  VARCHAR(10)  NOT NULL,
    country      CHAR(2)      NOT NULL DEFAULT 'MX' CHECK (country ~ '^[A-Z]{2}$'),
    is_default   BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT ck_addr_cp_mx CHECK (country <> 'MX' OR postal_code ~ '^[0-9]{5}$'),
    -- Necesaria para que los pedidos validen que la dirección pertenece al socio
    CONSTRAINT uq_addr_owner UNIQUE (address_id, card_code)
);
-- Solo una dirección predeterminada por tipo y socio
CREATE UNIQUE INDEX ux_addr_one_default
    ON bp.partner_addresses (card_code, address_type) WHERE is_default;

-- Personas de contacto
CREATE TABLE bp.partner_contacts (
    contact_id SERIAL       PRIMARY KEY,
    card_code  VARCHAR(20)  NOT NULL REFERENCES bp.business_partners (card_code) ON DELETE CASCADE,
    full_name  VARCHAR(100) NOT NULL,
    position   VARCHAR(80),
    department VARCHAR(60),
    email      VARCHAR(120) CHECK (email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'),
    phone      VARCHAR(20)  CHECK (phone ~ '^\+?[0-9 ]{10,18}$'),
    is_primary BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_contact_email UNIQUE (card_code, email)
);
CREATE UNIQUE INDEX ux_contact_one_primary
    ON bp.partner_contacts (card_code) WHERE is_primary;

-- ---------------------------------------------------------------------
-- 3. Proveedores: parámetros de compra para MRP y calidad (CoA)
-- ---------------------------------------------------------------------
-- Rediseño de la tabla supplier_rules: ahora el proveedor es una FK real
-- al dato maestro (CardCode) y no un texto libre.
CREATE TABLE bp.supplier_item_rules (
    rule_id        SERIAL        PRIMARY KEY,
    card_code      VARCHAR(20)   NOT NULL REFERENCES bp.business_partners (card_code),
    item_code      VARCHAR(30)   NOT NULL CHECK (item_code ~ '^[A-Z0-9-]{3,30}$'),
    is_preferred   BOOLEAN       NOT NULL DEFAULT FALSE,     -- PreferredVendorFlag
    lead_time_days SMALLINT      NOT NULL CHECK (lead_time_days BETWEEN 0 AND 365),
    moq            INTEGER       NOT NULL CHECK (moq > 0),   -- mínimo de compra
    order_multiple INTEGER       NOT NULL DEFAULT 1 CHECK (order_multiple > 0),
    unit_price     NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    currency_code  CHAR(3)       NOT NULL REFERENCES bp.currencies (currency_code),
    agreement_ref  VARCHAR(30),                              -- acuerdo marco
    requires_coa   BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_rule_supplier_item UNIQUE (card_code, item_code)
);
-- Un solo proveedor preferente por artículo
CREATE UNIQUE INDEX ux_rule_one_preferred
    ON bp.supplier_item_rules (item_code) WHERE is_preferred;

-- Certificados de Análisis (CoA) por lote recibido del proveedor
CREATE TABLE bp.supplier_certificates (
    coa_id      SERIAL       PRIMARY KEY,
    card_code   VARCHAR(20)  NOT NULL REFERENCES bp.business_partners (card_code),
    item_code   VARCHAR(30)  NOT NULL,
    lot_number  VARCHAR(30)  NOT NULL,
    issued_at   DATE         NOT NULL,
    coa_status  VARCHAR(10)  NOT NULL DEFAULT 'PENDING'
                CHECK (coa_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    reviewed_by VARCHAR(60),
    reviewed_at TIMESTAMPTZ,
    notes       VARCHAR(200),
    CONSTRAINT uq_coa_lot UNIQUE (card_code, item_code, lot_number),
    -- Un CoA aprobado o rechazado debe indicar quién y cuándo lo revisó
    CONSTRAINT ck_coa_review CHECK (
        coa_status = 'PENDING' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    ),
    -- El CoA debe corresponder a un artículo que el proveedor surte
    CONSTRAINT fk_coa_rule FOREIGN KEY (card_code, item_code)
        REFERENCES bp.supplier_item_rules (card_code, item_code)
);

-- Órdenes de compra a proveedor (una línea por orden para simplificar)
CREATE TABLE bp.purchase_orders (
    po_id                 SERIAL        PRIMARY KEY,
    card_code             VARCHAR(20)   NOT NULL REFERENCES bp.business_partners (card_code) ON DELETE RESTRICT,
    item_code             VARCHAR(30)   NOT NULL,
    quantity              INTEGER       NOT NULL CHECK (quantity > 0),
    unit_price            NUMERIC(12,2) CHECK (unit_price >= 0),
    currency_code         CHAR(3)       REFERENCES bp.currencies (currency_code),
    order_date            DATE          NOT NULL DEFAULT CURRENT_DATE,
    planned_release_date  DATE          NOT NULL,
    expected_delivery     DATE,
    received_date         DATE,
    po_status             VARCHAR(10)   NOT NULL DEFAULT 'OPEN'
                          CHECK (po_status IN ('OPEN', 'RECEIVED', 'CANCELLED')),
    source                VARCHAR(10)   NOT NULL DEFAULT 'MANUAL'
                          CHECK (source IN ('MANUAL', 'MRP')),
    mrp_recommendation_id INTEGER,      -- id de public.mrp_recommendations
    created_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT fk_po_rule FOREIGN KEY (card_code, item_code)
        REFERENCES bp.supplier_item_rules (card_code, item_code),
    CONSTRAINT ck_po_received CHECK (
        (po_status = 'RECEIVED') = (received_date IS NOT NULL)
    )
);

-- ---------------------------------------------------------------------
-- 4. Clientes: especificaciones de empaque y pedidos con ventana
-- ---------------------------------------------------------------------
CREATE TABLE bp.customer_packaging_specs (
    spec_id           SERIAL       PRIMARY KEY,
    card_code         VARCHAR(20)  NOT NULL REFERENCES bp.business_partners (card_code) ON DELETE CASCADE,
    item_code         VARCHAR(30)  NOT NULL,
    packaging_type    VARCHAR(30)  NOT NULL,
    units_per_package INTEGER      NOT NULL CHECK (units_per_package > 0),
    labeling          VARCHAR(100),
    tolerance_pct     NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (tolerance_pct BETWEEN 0 AND 100),
    CONSTRAINT uq_spec_customer_item UNIQUE (card_code, item_code)
);

CREATE TABLE bp.customer_orders (
    customer_order_id     VARCHAR(20)   PRIMARY KEY CHECK (customer_order_id ~ '^SO-[0-9]{4,}$'),
    card_code             VARCHAR(20)   NOT NULL REFERENCES bp.business_partners (card_code) ON DELETE RESTRICT,
    ship_to_address_id    INTEGER       NOT NULL,
    order_date            DATE          NOT NULL DEFAULT CURRENT_DATE,
    delivery_window_start DATE          NOT NULL,
    delivery_window_end   DATE          NOT NULL,
    currency_code         CHAR(3)       NOT NULL REFERENCES bp.currencies (currency_code),
    order_status          VARCHAR(15)   NOT NULL DEFAULT 'OPEN'
                          CHECK (order_status IN ('OPEN', 'IN_PRODUCTION', 'SHIPPED', 'DELIVERED', 'CANCELLED')),
    total_amount          NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    created_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),
    -- La dirección de entrega debe pertenecer al mismo cliente
    CONSTRAINT fk_so_ship_to FOREIGN KEY (ship_to_address_id, card_code)
        REFERENCES bp.partner_addresses (address_id, card_code),
    CONSTRAINT ck_so_window CHECK (
        delivery_window_end >= delivery_window_start
        AND delivery_window_start >= order_date
    )
);

CREATE TABLE bp.customer_order_lines (
    customer_order_id VARCHAR(20)   NOT NULL REFERENCES bp.customer_orders (customer_order_id) ON DELETE CASCADE,
    line_no           SMALLINT      NOT NULL CHECK (line_no > 0),
    item_code         VARCHAR(30)   NOT NULL,
    quantity          INTEGER       NOT NULL CHECK (quantity > 0),
    unit_price        NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    line_total        NUMERIC(14,2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
    PRIMARY KEY (customer_order_id, line_no)
);

-- ---------------------------------------------------------------------
-- 5. Trazabilidad: bitácora de decisiones y auditoría de cambios
-- ---------------------------------------------------------------------
CREATE TABLE bp.document_attempts (
    attempt_id    BIGSERIAL     PRIMARY KEY,
    card_code     VARCHAR(20)   NOT NULL,
    doc_type      VARCHAR(15)   NOT NULL CHECK (doc_type IN ('SALES_ORDER', 'PURCHASE_ORDER')),
    amount        NUMERIC(14,2) NOT NULL DEFAULT 0,
    currency_code CHAR(3),
    decision      VARCHAR(8)    NOT NULL CHECK (decision IN ('ALLOWED', 'REJECTED')),
    reason        VARCHAR(200)  NOT NULL,
    requested_by  VARCHAR(60)   NOT NULL DEFAULT current_user,
    attempted_at  TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE TABLE bp.audit_log (
    audit_id   BIGSERIAL   PRIMARY KEY,
    table_name VARCHAR(60) NOT NULL,
    operation  CHAR(6)     NOT NULL CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    record_key VARCHAR(60) NOT NULL,
    old_data   JSONB,
    new_data   JSONB,
    changed_by VARCHAR(60) NOT NULL DEFAULT current_user,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
