-- =====================================================================
-- MÓDULO DE INVENTARIO ERP - Precio final con descuento y cascada automática
-- Autor: 182843
-- Adaptado al esquema del equipo en la integración final (item_code,
-- partner_code, price_list.name) a partir de pricing_182843.sql, cuyo
-- esquema propio (item_id, list_code) no era compatible. Complementa la
-- sección 9 de 181884 (price_list, item_price, discount_group, sp_recalc_price_list).
-- =====================================================================
SET search_path = erp, public;

-- ---------------------------------------------------------------------
-- Precio final de un artículo para un cliente en una lista y fecha:
-- precio de lista menos el MEJOR descuento vigente que le aplique.
-- Un grupo de descuento aplica si (no restringe artículos o incluye el artículo)
-- y (no restringe clientes o incluye al cliente) y está vigente en la fecha.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_final_item_price(
    p_item_code       VARCHAR,
    p_partner_code    VARCHAR,
    p_price_list_name VARCHAR,
    p_on_date         DATE DEFAULT CURRENT_DATE)
RETURNS NUMERIC(19,6)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_price    NUMERIC(19,6);
    v_discount NUMERIC(7,4);
BEGIN
    SELECT ip.price INTO v_price
      FROM item_price ip JOIN price_list pl USING (price_list_id)
     WHERE ip.item_code = p_item_code AND pl.name = p_price_list_name;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'PriceNotFound: % no tiene precio en la lista %', p_item_code, p_price_list_name
              USING ERRCODE = 'P0001';
    END IF;

    SELECT COALESCE(MAX(d.discount_pct), 0) INTO v_discount
      FROM discount_group d
     WHERE (d.valid_from IS NULL OR p_on_date >= d.valid_from)
       AND (d.valid_to   IS NULL OR p_on_date <= d.valid_to)
       AND (NOT EXISTS (SELECT 1 FROM discount_group_item x WHERE x.discount_group_id = d.discount_group_id)
            OR EXISTS (SELECT 1 FROM discount_group_item x
                        WHERE x.discount_group_id = d.discount_group_id AND x.item_code = p_item_code))
       AND (NOT EXISTS (SELECT 1 FROM discount_group_partner x WHERE x.discount_group_id = d.discount_group_id)
            OR EXISTS (SELECT 1 FROM discount_group_partner x
                        WHERE x.discount_group_id = d.discount_group_id AND x.partner_code = p_partner_code));

    RETURN ROUND(v_price * (1 - v_discount / 100), 6);
END $$;

-- ---------------------------------------------------------------------
-- Cascada automática: al capturar o cambiar un precio, se recalculan todas
-- las listas que derivan de esa lista (sin tener que llamar sp_recalc a mano).
-- Una bandera de sesión evita que las inserciones de la propia cascada vuelvan
-- a disparar el recálculo.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_item_price_cascade() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF COALESCE(current_setting('erp.price_cascade_active', TRUE), 'off') = 'on' THEN
        RETURN NULL;
    END IF;
    PERFORM set_config('erp.price_cascade_active', 'on', TRUE);
    BEGIN
        CALL sp_recalc_price_list(NEW.price_list_id);
    EXCEPTION WHEN OTHERS THEN
        PERFORM set_config('erp.price_cascade_active', 'off', TRUE);
        RAISE;
    END;
    PERFORM set_config('erp.price_cascade_active', 'off', TRUE);
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS trg_item_price_cascade ON item_price;
CREATE TRIGGER trg_item_price_cascade
    AFTER INSERT OR UPDATE OF price ON item_price
    FOR EACH ROW EXECUTE FUNCTION trg_item_price_cascade();
