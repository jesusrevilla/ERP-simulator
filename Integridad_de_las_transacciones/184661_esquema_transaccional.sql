-- =====================================================================
-- Control Transaccional de Compras y Ventas (184661)
-- Esquema PostgreSQL basado en sql/comercial_schema_sqlite.sql
-- Issue: #251
--
-- Contenido:
--   1. Tablas con restricciones (PK, FK, CHECK, UNIQUE, NOT NULL)
--   2. Índices
--   3. Vistas para los agentes
--   4. Triggers de integridad
--   5. Procedimientos almacenados transaccionales
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. TABLAS
-- ---------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS commercial_users (
    id      SERIAL PRIMARY KEY,
    email   TEXT    NOT NULL UNIQUE,
    role    TEXT    NOT NULL CHECK (role IN ('administrador', 'compras', 'ventas', 'almacen')),
    active  BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS commercial_products (
    id             SERIAL PRIMARY KEY,
    sku            TEXT    NOT NULL UNIQUE,
    name           TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    price_cents    INTEGER NOT NULL CHECK (price_cents > 0),
    cost_cents     INTEGER NOT NULL DEFAULT 0 CHECK (cost_cents >= 0),
    stock          INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    minimum_stock  INTEGER NOT NULL DEFAULT 0 CHECK (minimum_stock >= 0),
    active         BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS commercial_suppliers (
    id      SERIAL PRIMARY KEY,
    name    TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    email   TEXT,
    active  BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS commercial_customers (
    id      SERIAL PRIMARY KEY,
    name    TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    email   TEXT,
    active  BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS commercial_purchases (
    id            SERIAL PRIMARY KEY,
    supplier_id   INTEGER   NOT NULL REFERENCES commercial_suppliers(id) ON DELETE RESTRICT,
    user_id       INTEGER   NOT NULL REFERENCES commercial_users(id) ON DELETE RESTRICT,
    status        TEXT      NOT NULL DEFAULT 'Borrador' CHECK (status IN ('Borrador', 'Confirmada')),
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_at  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS commercial_purchase_lines (
    id               SERIAL PRIMARY KEY,
    purchase_id      INTEGER NOT NULL REFERENCES commercial_purchases(id) ON DELETE RESTRICT,
    product_id       INTEGER NOT NULL REFERENCES commercial_products(id) ON DELETE RESTRICT,
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_cost_cents  INTEGER NOT NULL CHECK (unit_cost_cents >= 0)
);

CREATE TABLE IF NOT EXISTS commercial_sales (
    id                   SERIAL PRIMARY KEY,
    customer_id          INTEGER   NOT NULL REFERENCES commercial_customers(id) ON DELETE RESTRICT,
    user_id              INTEGER   NOT NULL REFERENCES commercial_users(id) ON DELETE RESTRICT,
    status               TEXT      NOT NULL DEFAULT 'Borrador'
                                   CHECK (status IN ('Borrador', 'Confirmada', 'Cancelada')),
    created_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_at         TIMESTAMP,
    cancelled_at         TIMESTAMP,
    cancellation_reason  TEXT
);

CREATE TABLE IF NOT EXISTS commercial_sale_lines (
    id                SERIAL PRIMARY KEY,
    sale_id           INTEGER NOT NULL REFERENCES commercial_sales(id) ON DELETE RESTRICT,
    product_id        INTEGER NOT NULL REFERENCES commercial_products(id) ON DELETE RESTRICT,
    quantity          INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents  INTEGER NOT NULL CHECK (unit_price_cents > 0)
);

CREATE TABLE IF NOT EXISTS commercial_movements (
    id              SERIAL PRIMARY KEY,
    product_id      INTEGER   NOT NULL REFERENCES commercial_products(id) ON DELETE RESTRICT,
    user_id         INTEGER   NOT NULL REFERENCES commercial_users(id) ON DELETE RESTRICT,
    movement_type   TEXT      NOT NULL
                              CHECK (movement_type IN ('ALTA', 'RECEPCION', 'VENTA', 'CANCELACION', 'AJUSTE')),
    quantity_delta  INTEGER   NOT NULL CHECK (quantity_delta <> 0),
    document_type   TEXT      NOT NULL,
    document_id     INTEGER,
    reason          TEXT,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS commercial_audit (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER   NOT NULL REFERENCES commercial_users(id) ON DELETE RESTRICT,
    action      TEXT      NOT NULL,
    entity      TEXT      NOT NULL,
    entity_id   INTEGER   NOT NULL,
    details     TEXT,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------
-- 2. ÍNDICES
-- ---------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_movements_product   ON commercial_movements (product_id, created_at);
CREATE INDEX IF NOT EXISTS idx_movements_document  ON commercial_movements (document_type, document_id);
CREATE INDEX IF NOT EXISTS idx_sale_lines_sale     ON commercial_sale_lines (sale_id);
CREATE INDEX IF NOT EXISTS idx_purchase_lines_pur  ON commercial_purchase_lines (purchase_id);
CREATE INDEX IF NOT EXISTS idx_sales_status        ON commercial_sales (status);
CREATE INDEX IF NOT EXISTS idx_purchases_status    ON commercial_purchases (status);

-- ---------------------------------------------------------------------
-- 3. VISTAS
-- ---------------------------------------------------------------------

-- Productos con existencias en o por debajo del mínimo (alerta de reabastecimiento)
CREATE OR REPLACE VIEW vw_stock_critico AS
SELECT sku, name, stock, minimum_stock, minimum_stock - stock AS faltante_para_minimo
FROM commercial_products
WHERE active AND stock <= minimum_stock;

-- Compras y ventas que siguen en Borrador, con su total
CREATE OR REPLACE VIEW vw_documentos_pendientes AS
SELECT 'COMPRA' AS tipo, p.id, p.created_at,
       count(l.id) AS renglones, COALESCE(sum(l.quantity * l.unit_cost_cents), 0) AS total_cents
FROM commercial_purchases p
LEFT JOIN commercial_purchase_lines l ON l.purchase_id = p.id
WHERE p.status = 'Borrador'
GROUP BY p.id
UNION ALL
SELECT 'VENTA', s.id, s.created_at,
       count(l.id), COALESCE(sum(l.quantity * l.unit_price_cents), 0)
FROM commercial_sales s
LEFT JOIN commercial_sale_lines l ON l.sale_id = s.id
WHERE s.status = 'Borrador'
GROUP BY s.id;

-- ---------------------------------------------------------------------
-- 4. TRIGGERS DE INTEGRIDAD
-- ---------------------------------------------------------------------

-- 4.1 Solo se permiten estas transiciones de estado:
--     Venta:  Borrador -> Confirmada -> Cancelada
--     Compra: Borrador -> Confirmada
CREATE OR REPLACE FUNCTION fn_validar_transicion_estado()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = OLD.status THEN
        RETURN NEW;
    END IF;
    IF (OLD.status = 'Borrador'   AND NEW.status = 'Confirmada')
    OR (OLD.status = 'Confirmada' AND NEW.status = 'Cancelada' AND TG_TABLE_NAME = 'commercial_sales') THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'Transición de estado no permitida en %: % -> %', TG_TABLE_NAME, OLD.status, NEW.status;
END;
$$;

DROP TRIGGER IF EXISTS trg_transicion_venta ON commercial_sales;
CREATE TRIGGER trg_transicion_venta
BEFORE UPDATE OF status ON commercial_sales
FOR EACH ROW EXECUTE FUNCTION fn_validar_transicion_estado();

DROP TRIGGER IF EXISTS trg_transicion_compra ON commercial_purchases;
CREATE TRIGGER trg_transicion_compra
BEFORE UPDATE OF status ON commercial_purchases
FOR EACH ROW EXECUTE FUNCTION fn_validar_transicion_estado();

-- 4.2 Los movimientos de inventario son la bitácora: no se modifican ni se borran
CREATE OR REPLACE FUNCTION fn_movimientos_inmutables()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Los movimientos de inventario no se pueden modificar ni eliminar (id %)', OLD.id;
END;
$$;

DROP TRIGGER IF EXISTS trg_movimientos_inmutables ON commercial_movements;
CREATE TRIGGER trg_movimientos_inmutables
BEFORE UPDATE OR DELETE ON commercial_movements
FOR EACH ROW EXECUTE FUNCTION fn_movimientos_inmutables();

-- ---------------------------------------------------------------------
-- 5. PROCEDIMIENTOS ALMACENADOS
--    Si cualquier paso falla (RAISE EXCEPTION), PostgreSQL revierte
--    todo lo que hizo el procedimiento: no quedan cambios a medias.
-- ---------------------------------------------------------------------

-- 5.1 Confirmar compra: suma existencias, registra movimientos y auditoría
CREATE OR REPLACE PROCEDURE sp_confirmar_compra(p_purchase_id INTEGER, p_user_id INTEGER)
LANGUAGE plpgsql
AS $$
DECLARE
    v_status TEXT;
    v_linea  RECORD;
    v_lineas INTEGER := 0;
BEGIN
    -- Bloquea la compra: nadie más puede confirmarla al mismo tiempo
    SELECT status INTO v_status
    FROM commercial_purchases
    WHERE id = p_purchase_id
    FOR UPDATE;

    IF v_status IS NULL OR v_status <> 'Borrador' THEN
        RAISE EXCEPTION 'Compra % inexistente o ya confirmada', p_purchase_id;
    END IF;

    FOR v_linea IN
        SELECT product_id, quantity FROM commercial_purchase_lines
        WHERE purchase_id = p_purchase_id ORDER BY id
    LOOP
        UPDATE commercial_products SET stock = stock + v_linea.quantity
        WHERE id = v_linea.product_id;

        INSERT INTO commercial_movements
            (product_id, user_id, movement_type, quantity_delta, document_type, document_id)
        VALUES (v_linea.product_id, p_user_id, 'RECEPCION', v_linea.quantity, 'COMPRA', p_purchase_id);

        v_lineas := v_lineas + 1;
    END LOOP;

    IF v_lineas = 0 THEN
        RAISE EXCEPTION 'Compra % sin detalles', p_purchase_id;
    END IF;

    UPDATE commercial_purchases
    SET status = 'Confirmada', confirmed_at = CURRENT_TIMESTAMP
    WHERE id = p_purchase_id;

    INSERT INTO commercial_audit (user_id, action, entity, entity_id)
    VALUES (p_user_id, 'CONFIRMAR_COMPRA', 'compra', p_purchase_id);
END;
$$;

-- 5.2 Confirmar venta: descuenta existencias solo si alcanzan (todo o nada)
CREATE OR REPLACE PROCEDURE sp_confirmar_venta(p_sale_id INTEGER, p_user_id INTEGER)
LANGUAGE plpgsql
AS $$
DECLARE
    v_status TEXT;
    v_linea  RECORD;
    v_lineas INTEGER := 0;
BEGIN
    SELECT status INTO v_status
    FROM commercial_sales
    WHERE id = p_sale_id
    FOR UPDATE;

    IF v_status IS NULL OR v_status <> 'Borrador' THEN
        RAISE EXCEPTION 'Venta % inexistente o ya procesada', p_sale_id;
    END IF;

    FOR v_linea IN
        SELECT l.product_id, l.quantity, p.sku
        FROM commercial_sale_lines l
        JOIN commercial_products p ON p.id = l.product_id
        WHERE l.sale_id = p_sale_id ORDER BY l.id
    LOOP
        -- Valida y descuenta en una sola sentencia
        UPDATE commercial_products
        SET stock = stock - v_linea.quantity
        WHERE id = v_linea.product_id AND stock >= v_linea.quantity;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Existencias insuficientes de % para la venta %', v_linea.sku, p_sale_id;
        END IF;

        INSERT INTO commercial_movements
            (product_id, user_id, movement_type, quantity_delta, document_type, document_id)
        VALUES (v_linea.product_id, p_user_id, 'VENTA', -v_linea.quantity, 'VENTA', p_sale_id);

        v_lineas := v_lineas + 1;
    END LOOP;

    IF v_lineas = 0 THEN
        RAISE EXCEPTION 'Venta % sin detalles', p_sale_id;
    END IF;

    UPDATE commercial_sales
    SET status = 'Confirmada', confirmed_at = CURRENT_TIMESTAMP
    WHERE id = p_sale_id;

    INSERT INTO commercial_audit (user_id, action, entity, entity_id)
    VALUES (p_user_id, 'CONFIRMAR_VENTA', 'venta', p_sale_id);
END;
$$;

-- 5.3 Cancelar venta: reintegra existencias una sola vez
CREATE OR REPLACE PROCEDURE sp_cancelar_venta(p_sale_id INTEGER, p_user_id INTEGER, p_motivo TEXT)
LANGUAGE plpgsql
AS $$
DECLARE
    v_status TEXT;
    v_linea  RECORD;
BEGIN
    IF p_motivo IS NULL OR length(trim(p_motivo)) = 0 THEN
        RAISE EXCEPTION 'Motivo de cancelación obligatorio';
    END IF;

    SELECT status INTO v_status
    FROM commercial_sales
    WHERE id = p_sale_id
    FOR UPDATE;

    IF v_status IS NULL OR v_status <> 'Confirmada' THEN
        RAISE EXCEPTION 'Solo se puede cancelar una vez una venta confirmada (venta %)', p_sale_id;
    END IF;

    FOR v_linea IN
        SELECT product_id, quantity FROM commercial_sale_lines
        WHERE sale_id = p_sale_id ORDER BY id
    LOOP
        UPDATE commercial_products SET stock = stock + v_linea.quantity
        WHERE id = v_linea.product_id;

        INSERT INTO commercial_movements
            (product_id, user_id, movement_type, quantity_delta, document_type, document_id, reason)
        VALUES (v_linea.product_id, p_user_id, 'CANCELACION', v_linea.quantity, 'VENTA', p_sale_id, trim(p_motivo));
    END LOOP;

    UPDATE commercial_sales
    SET status = 'Cancelada', cancelled_at = CURRENT_TIMESTAMP, cancellation_reason = trim(p_motivo)
    WHERE id = p_sale_id;

    INSERT INTO commercial_audit (user_id, action, entity, entity_id, details)
    VALUES (p_user_id, 'CANCELAR_VENTA', 'venta', p_sale_id, trim(p_motivo));
END;
$$;
