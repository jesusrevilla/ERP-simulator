-- =====================================================================
-- 05_integracion_mrp.sql - Vincula mrp_recommendations.supplier_code con
--                          el CardCode del socio (pendiente documentado
--                          en business-partners.md)
-- Autor: Diego (INFERNUSRT23) - 182735
-- ---------------------------------------------------------------------
-- Si las tablas de integración no existen, el script solo avisa y no falla.
-- =====================================================================
SET search_path TO bp, public;

DO $integracion$
BEGIN
    IF to_regclass('public.mrp_recommendations') IS NULL
       OR to_regclass('public.materials') IS NULL THEN
        RAISE NOTICE 'public.mrp_recommendations/materials no existen: se omite la integración MRP';
        RETURN;
    END IF;

    -- Vista: cada recomendación del MRP validada contra el dato maestro
    EXECUTE $v$
    CREATE OR REPLACE VIEW bp.vw_mrp_recommendations_validated AS
    SELECT r.id                    AS recommendation_id,
           m.code                  AS item_code,
           r.supplier_code,
           p.card_name,
           r.suggested_quantity,
           r.planned_release_date,
           r.status,
           sr.moq,
           sr.order_multiple,
           CASE
               WHEN p.card_code IS NULL  THEN FALSE
               WHEN sr.rule_id IS NULL   THEN FALSE
               ELSE e.is_allowed
                    AND r.suggested_quantity >= sr.moq
                    AND r.suggested_quantity % sr.order_multiple = 0
           END                     AS can_convert,
           CASE
               WHEN p.card_code IS NULL THEN 'supplier_code no existe como CardCode'
               WHEN sr.rule_id IS NULL  THEN 'El proveedor no tiene regla de compra para el material'
               WHEN NOT e.is_allowed    THEN e.decision_reason
               WHEN r.suggested_quantity < sr.moq THEN format('Cantidad menor al MOQ (%s)', sr.moq)
               WHEN r.suggested_quantity % sr.order_multiple <> 0
                    THEN format('Cantidad no múltiplo de %s', sr.order_multiple)
               ELSE 'Lista para convertirse en orden de compra'
           END                     AS validation_message
    FROM public.mrp_recommendations r
    JOIN public.materials m           ON m.id = r.material_id
    LEFT JOIN bp.business_partners p  ON p.card_code = r.supplier_code
    LEFT JOIN bp.supplier_item_rules sr
           ON sr.card_code = r.supplier_code AND sr.item_code = m.code
    LEFT JOIN LATERAL bp.fn_check_partner_eligibility(
           r.supplier_code, 'PURCHASE_ORDER', 0, sr.currency_code) e ON TRUE
    $v$;

    -- Función: aprueba la recomendación y genera la OC, o la rechaza
    EXECUTE $f$
    CREATE OR REPLACE FUNCTION bp.fn_approve_mrp_recommendation(p_recommendation_id INTEGER)
    RETURNS TABLE (po_id INTEGER, result_status VARCHAR, message TEXT)
    LANGUAGE plpgsql AS $body$
    DECLARE
        v_rec   bp.vw_mrp_recommendations_validated%ROWTYPE;
        v_po_id INTEGER;
    BEGIN
        SELECT * INTO v_rec FROM bp.vw_mrp_recommendations_validated
        WHERE recommendation_id = p_recommendation_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Recomendación % no existe', p_recommendation_id;
        ELSIF v_rec.status <> 'pending' THEN
            RAISE EXCEPTION 'La recomendación % ya fue procesada (%)', p_recommendation_id, v_rec.status;
        END IF;

        IF NOT v_rec.can_convert THEN
            UPDATE public.mrp_recommendations SET status = 'rejected' WHERE id = p_recommendation_id;
            IF v_rec.card_name IS NOT NULL THEN
                INSERT INTO bp.document_attempts (card_code, doc_type, decision, reason)
                VALUES (v_rec.supplier_code, 'PURCHASE_ORDER', 'REJECTED',
                        left(format('MRP #%s: %s', p_recommendation_id, v_rec.validation_message), 200));
            END IF;
            RETURN QUERY SELECT NULL::INTEGER, 'rejected'::VARCHAR, v_rec.validation_message;
            RETURN;
        END IF;

        INSERT INTO bp.purchase_orders (card_code, item_code, quantity, planned_release_date,
                                        source, mrp_recommendation_id)
        VALUES (v_rec.supplier_code, v_rec.item_code, v_rec.suggested_quantity,
                v_rec.planned_release_date, 'MRP', p_recommendation_id)
        RETURNING purchase_orders.po_id INTO v_po_id;

        UPDATE public.mrp_recommendations SET status = 'approved' WHERE id = p_recommendation_id;

        INSERT INTO bp.document_attempts (card_code, doc_type, decision, reason)
        VALUES (v_rec.supplier_code, 'PURCHASE_ORDER', 'ALLOWED',
                format('MRP #%s convertida en OC %s', p_recommendation_id, v_po_id));

        RETURN QUERY SELECT v_po_id, 'approved'::VARCHAR, 'Orden de compra generada'::TEXT;
    END;
    $body$
    $f$;

    -- Datos de demostración (solo si mrp_recommendations está vacía)
    IF NOT EXISTS (SELECT 1 FROM public.mrp_recommendations) THEN
        INSERT INTO public.materials (code, name) VALUES
            ('CPU-RYZEN7', 'Procesador Ryzen 7'),
            ('RAM-16DDR5', 'Memoria RAM 16GB DDR5'),
            ('SSD-1TB',    'Unidad SSD 1TB'),
            ('PSU-650W',   'Fuente de poder 650W')
        ON CONFLICT (code) DO NOTHING;

        INSERT INTO public.mrp_recommendations
            (material_id, supplier_code, suggested_quantity, planned_release_date, unit_price, agreement_ref)
        SELECT m.id, d.supplier, d.qty, CURRENT_DATE + d.days, d.price, d.agreement
        FROM (VALUES
            ('CPU-RYZEN7', 'BP-V-001', 25,  7, 4200.00, 'AM-DELTA-2026'),  -- válida
            ('SSD-1TB',    'BP-V-003', 30,  3, 1300.00, 'AM-ALMA-2026'),   -- proveedor bloqueado
            ('RAM-16DDR5', 'BP-V-001', 15,  5,  900.00, 'AM-DELTA-2026'),  -- debajo del MOQ (20)
            ('PSU-650W',   'PROV-X99', 50, 10, 1100.00, NULL)              -- CardCode inexistente
        ) AS d(code, supplier, qty, days, price, agreement)
        JOIN public.materials m ON m.code = d.code;
    END IF;

    RAISE NOTICE 'Integración MRP creada: bp.vw_mrp_recommendations_validated y bp.fn_approve_mrp_recommendation()';
END;
$integracion$;
