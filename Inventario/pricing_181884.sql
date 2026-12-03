-- Seccion 9 del esquema erp: listas de precios, descuentos, cascada y bloqueo de ciclos
-- Matricula: 181884

CREATE SCHEMA IF NOT EXISTS erp;
SET search_path = erp, public;

-- Listas de precios con jerarquia (lista hija = lista base * factor)
CREATE TABLE IF NOT EXISTS price_list (
    price_list_id   SERIAL PRIMARY KEY,
    name            VARCHAR(80) NOT NULL UNIQUE,
    base_list_id    INT REFERENCES price_list(price_list_id),
    factor          NUMERIC(12,6) NOT NULL DEFAULT 1 CHECK (factor > 0),
    CHECK (base_list_id IS NULL OR base_list_id <> price_list_id)
);

-- Relacion con sales_order (se agrega solo si no existe todavia)
DO $$
BEGIN
    IF to_regclass('erp.sales_order') IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM pg_constraint
            WHERE conname = 'fk_so_price_list'
              AND conrelid = 'erp.sales_order'::regclass
       ) THEN
        ALTER TABLE erp.sales_order
            ADD CONSTRAINT fk_so_price_list
            FOREIGN KEY (price_list_id) REFERENCES erp.price_list(price_list_id);
    END IF;
END $$;

-- Precios por articulo y lista; is_manual evita que la cascada pise precios capturados a mano
CREATE TABLE IF NOT EXISTS item_price (
    price_list_id INT NOT NULL REFERENCES price_list(price_list_id),
    item_code     VARCHAR(50) NOT NULL REFERENCES item(item_code),
    price         NUMERIC(19,6) NOT NULL CHECK (price >= 0),
    is_manual     BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (price_list_id, item_code)
);

-- por si la tabla ya venia creada desde el schema base sin is_manual
ALTER TABLE erp.item_price
    ADD COLUMN IF NOT EXISTS is_manual BOOLEAN NOT NULL DEFAULT FALSE;

-- Grupos de descuento con vigencia
CREATE TABLE IF NOT EXISTS discount_group (
    discount_group_id SERIAL PRIMARY KEY,
    name              VARCHAR(80) NOT NULL UNIQUE,
    discount_pct      NUMERIC(7,4) NOT NULL CHECK (discount_pct BETWEEN 0 AND 100),
    valid_from        DATE,
    valid_to          DATE,
    CONSTRAINT ck_discount_valid_dates CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);

ALTER TABLE erp.discount_group
    ADD COLUMN IF NOT EXISTS valid_from DATE;
ALTER TABLE erp.discount_group
    ADD COLUMN IF NOT EXISTS valid_to DATE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
         WHERE conname = 'ck_discount_valid_dates'
           AND conrelid = 'erp.discount_group'::regclass
    ) THEN
        ALTER TABLE erp.discount_group
            ADD CONSTRAINT ck_discount_valid_dates
            CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS discount_group_item (
    discount_group_id INT NOT NULL REFERENCES discount_group(discount_group_id),
    item_code         VARCHAR(50) NOT NULL REFERENCES item(item_code),
    PRIMARY KEY (discount_group_id, item_code)
);

CREATE TABLE IF NOT EXISTS discount_group_partner (
    discount_group_id INT NOT NULL REFERENCES discount_group(discount_group_id),
    partner_code      VARCHAR(30) NOT NULL REFERENCES business_partner(partner_code),
    PRIMARY KEY (discount_group_id, partner_code)
);

CREATE INDEX IF NOT EXISTS ix_price_list_base ON erp.price_list (base_list_id);
CREATE INDEX IF NOT EXISTS ix_item_price_item ON erp.item_price (item_code);

-- Trigger con WITH RECURSIVE para bloquear ciclos tipo A -> B -> A o mas largos
CREATE OR REPLACE FUNCTION erp.trg_check_price_list_cycle()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    v_has_cycle BOOLEAN;
BEGIN
    IF NEW.base_list_id IS NULL THEN
        RETURN NEW;
    END IF;

    IF NEW.price_list_id IS NOT NULL AND NEW.base_list_id = NEW.price_list_id THEN
        RAISE EXCEPTION 'PriceListCycle: una lista de precios no puede ser base de si misma (id=%)', NEW.price_list_id
              USING ERRCODE = 'P0001';
    END IF;

    -- recorremos los ancestros empezando desde la nueva base_list_id
    -- si nos topamos con NEW.price_list_id entonces se cerraria un ciclo
    WITH RECURSIVE ancestros AS (
        SELECT pl.price_list_id, pl.base_list_id, 1 AS depth
          FROM erp.price_list pl
         WHERE pl.price_list_id = NEW.base_list_id
        UNION ALL
        SELECT p.price_list_id, p.base_list_id, a.depth + 1
          FROM erp.price_list p
          JOIN ancestros a ON p.price_list_id = a.base_list_id
         WHERE a.depth < 100
    )
    SELECT EXISTS (
        SELECT 1 FROM ancestros WHERE price_list_id = NEW.price_list_id
    ) INTO v_has_cycle;

    IF v_has_cycle THEN
        RAISE EXCEPTION 'PriceListCycle: no se permiten ciclos en la jerarquia de listas (lista % -> base %)',
              NEW.price_list_id, NEW.base_list_id
              USING ERRCODE = 'P0001';
    END IF;

    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_price_list_no_cycle ON erp.price_list;
CREATE TRIGGER trg_price_list_no_cycle
    BEFORE INSERT OR UPDATE OF base_list_id ON erp.price_list
    FOR EACH ROW EXECUTE FUNCTION erp.trg_check_price_list_cycle();

-- Recalcula en cascada todas las listas hijas a partir de p_price_list_id
-- precio hijo = precio padre * factor; si un precio tiene is_manual = TRUE no se sobrescribe
CREATE OR REPLACE PROCEDURE erp.sp_recalc_price_list(p_price_list_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_node RECORD;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM erp.price_list WHERE price_list_id = p_price_list_id) THEN
        RAISE EXCEPTION 'PriceListNotFound: no existe la lista de precios %', p_price_list_id
              USING ERRCODE = 'P0001';
    END IF;

    -- bajamos nivel por nivel (depth ASC) para que las nietas tomen el precio ya recalculado de su padre
    FOR v_node IN
        WITH RECURSIVE arbol AS (
            SELECT pl.price_list_id, pl.base_list_id, pl.factor, 1 AS depth
              FROM erp.price_list pl
             WHERE pl.base_list_id = p_price_list_id
            UNION ALL
            SELECT h.price_list_id, h.base_list_id, h.factor, a.depth + 1
              FROM erp.price_list h
              JOIN arbol a ON h.base_list_id = a.price_list_id
             WHERE a.depth < 100
        )
        SELECT price_list_id, base_list_id, factor, depth
          FROM arbol
         ORDER BY depth ASC, price_list_id ASC
    LOOP
        INSERT INTO erp.item_price (price_list_id, item_code, price, is_manual)
        SELECT
            v_node.price_list_id,
            bp.item_code,
            ROUND(bp.price * v_node.factor, 6),
            FALSE
        FROM erp.item_price bp
        WHERE bp.price_list_id = v_node.base_list_id
        ON CONFLICT (price_list_id, item_code) DO UPDATE
            SET price = EXCLUDED.price
          WHERE erp.item_price.is_manual = FALSE;
    END LOOP;
END $$;
