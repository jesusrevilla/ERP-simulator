-- Procedimientos de contabilizacion, reversion, mapa de cuentas y bitacora
-- Ian Cruz - 182134

SET search_path = erp, public;

-- Cuentas base para que el mapa de cuentas no truene si aun no corren los seeds
INSERT INTO erp.gl_account (account_code, name) VALUES
    ('1150', 'Inventario de Mercancías'),
    ('1155', 'Inventario en Tránsito (Transferencias)'),
    ('2105', 'Proveedores / Facturas por Recibir (GR-IR)'),
    ('5100', 'Costo de Ventas')
ON CONFLICT (account_code) DO NOTHING;

-- Mapa de cuentas segun el tipo de movimiento
CREATE TABLE IF NOT EXISTS erp.inventory_account_map (
    doc_type        erp.inv_doc_type PRIMARY KEY,
    debit_account   VARCHAR(20) NOT NULL REFERENCES erp.gl_account(account_code),
    credit_account  VARCHAR(20) NOT NULL REFERENCES erp.gl_account(account_code),
    CHECK (doc_type <> 'REVERSION')
);

INSERT INTO erp.inventory_account_map (doc_type, debit_account, credit_account) VALUES
    ('ENTRADA',            '1150', '2105'),
    ('SALIDA',             '5100', '1150'),
    ('DEVOLUCION_ENTRADA', '1150', '5100'),
    ('DEVOLUCION_SALIDA',  '2105', '1150'),
    ('TRANSFERENCIA',      '1150', '1150')
ON CONFLICT (doc_type) DO UPDATE
SET debit_account  = EXCLUDED.debit_account,
    credit_account = EXCLUDED.credit_account;

-- Bitacora de auditoria para revisar movimientos, cancelaciones y reversiones
CREATE TABLE IF NOT EXISTS erp.inventory_audit_log (
    log_id      BIGSERIAL PRIMARY KEY,
    doc_id      BIGINT NOT NULL REFERENCES erp.inventory_doc(doc_id),
    action      VARCHAR(30) NOT NULL
                CHECK (action IN ('POSTED', 'CANCELLED', 'REVERSED')),
    db_user     VARCHAR(60) NOT NULL DEFAULT current_user,
    logged_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    detail      JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS ix_audit_log_doc       ON erp.inventory_audit_log (doc_id);
CREATE INDEX IF NOT EXISTS ix_audit_log_user_date ON erp.inventory_audit_log (db_user, logged_at);
CREATE INDEX IF NOT EXISTS ix_audit_log_detail    ON erp.inventory_audit_log USING GIN (detail);

-- Trigger que llena la bitacora cuando se publica o cancela un documento
CREATE OR REPLACE FUNCTION erp.trg_audit_inventory_doc()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    v_action       VARCHAR(30);
    v_hour         INT;
    v_out_of_hours BOOLEAN;
BEGIN
    -- marcamos fuera de horario si pasa antes de las 7am o despues de las 8pm
    v_hour := EXTRACT(HOUR FROM now());
    v_out_of_hours := (v_hour < 7 OR v_hour >= 20);

    IF TG_OP = 'INSERT' AND NEW.status = 'PUBLICADO' THEN
        v_action := CASE WHEN NEW.doc_type = 'REVERSION' THEN 'REVERSED' ELSE 'POSTED' END;
    ELSIF TG_OP = 'UPDATE' AND OLD.status = 'PUBLICADO' AND NEW.status = 'CANCELADO' THEN
        v_action := 'CANCELLED';
    ELSE
        RETURN NEW;
    END IF;

    INSERT INTO erp.inventory_audit_log (doc_id, action, db_user, logged_at, detail)
    VALUES (
        NEW.doc_id,
        v_action,
        current_user,
        now(),
        jsonb_build_object(
            'doc_type',           NEW.doc_type::text,
            'doc_date',           NEW.doc_date,
            'status',             NEW.status::text,
            'je_id',              NEW.je_id,
            'reversal_of_doc_id', NEW.reversal_of_doc_id,
            'created_by',         NEW.created_by,
            'out_of_hours',       v_out_of_hours,
            'txid',               txid_current()
        )
    );

    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_inventory_doc_audit ON erp.inventory_doc;
CREATE TRIGGER trg_inventory_doc_audit
    AFTER INSERT OR UPDATE ON erp.inventory_doc
    FOR EACH ROW EXECUTE FUNCTION erp.trg_audit_inventory_doc();

-- Procedimiento principal para registrar movimientos de inventario en una sola transaccion
-- Ejemplo de p_lines:
-- [{"item_code":"A1","warehouse_id":1,"qty":10,"uom_code":"PZA","unit_cost":50}]
-- Campos opcionales por linea: bin_id, batch_id, target_warehouse_id, target_bin_id, serial_ids
CREATE OR REPLACE PROCEDURE erp.sp_post_inventory_movement(
    p_doc_type      erp.inv_doc_type,
    p_lines         JSONB,
    p_memo          VARCHAR(255) DEFAULT NULL,
    INOUT p_doc_id  BIGINT DEFAULT NULL,
    INOUT p_je_id   BIGINT DEFAULT NULL
)
LANGUAGE plpgsql AS $$
DECLARE
    v_line             RECORD;
    v_item             erp.item%ROWTYPE;
    v_base_uom         VARCHAR(20);
    v_uom_code         VARCHAR(20);
    v_factor           NUMERIC(19,6);
    v_qty_base_abs     NUMERIC(19,6);
    v_signed_qty_base  NUMERIC(19,6);
    v_cur_on_hand      NUMERIC(19,6);
    v_cur_batch_qty    NUMERIC(19,6);
    v_prev_item_qty    NUMERIC(19,6);
    v_eff_unit_cost    NUMERIC(19,6);
    v_issue_total_cost NUMERIC(19,6);
    v_line_amount      NUMERIC(19,6);
    v_total_amount     NUMERIC(19,6) := 0;
    v_debit_acct       VARCHAR(20);
    v_credit_acct      VARCHAR(20);
    v_line_no          INT := 0;
    v_line_id          BIGINT;
    v_serial_id        BIGINT;
    v_remaining        NUMERIC(19,6);
    v_take             NUMERIC(19,6);
    v_layer            RECORD;
    v_has_fn_issue     BOOLEAN;
    v_has_fn_receipt   BOOLEAN;
    v_has_fn_uom       BOOLEAN;
BEGIN
    -- (integración final) el SET CONSTRAINTS ALL IMMEDIATE del final dura toda la
    -- transacción: se regresa a DEFERRED para poder registrar varios movimientos
    -- en la misma transacción sin que el asiento se valide antes de tener líneas
    SET CONSTRAINTS ALL DEFERRED;

    IF p_doc_type = 'REVERSION' THEN
        RAISE EXCEPTION 'InvalidDocType: para reversiones utilice erp.sp_reverse_inventory_doc(p_doc_id).'
              USING ERRCODE = 'P0001';
    END IF;

    IF p_lines IS NULL OR jsonb_typeof(p_lines) <> 'array' OR jsonb_array_length(p_lines) = 0 THEN
        RAISE EXCEPTION 'EmptyDocument: p_lines debe ser un arreglo JSONB con al menos una línea.'
              USING ERRCODE = 'P0001';
    END IF;

    SELECT debit_account, credit_account
      INTO v_debit_acct, v_credit_acct
      FROM erp.inventory_account_map
     WHERE doc_type = p_doc_type;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'MissingAccountMap: no existe configuración contable para doc_type=%', p_doc_type
              USING ERRCODE = 'P0001';
    END IF;

    -- checamos si ya estan cargadas las funciones de UoM (182679) y costeo (integrante 5)
    v_has_fn_uom := to_regprocedure('erp.fn_convert_uom(character varying,numeric,character varying,character varying)') IS NOT NULL;
    v_has_fn_issue := to_regprocedure('erp.fn_issue_cost(character varying,integer,numeric)') IS NOT NULL;
    v_has_fn_receipt := to_regprocedure('erp.fn_receipt_cost(character varying,integer,bigint,numeric,numeric)') IS NOT NULL;

    -- ordenamos las lineas igual siempre para evitar deadlocks al hacer FOR UPDATE
    -- (integración final: se borra antes por si ya se llamó en la misma transacción;
    --  ON COMMIT DROP solo la elimina al terminar la transacción)
    DROP TABLE IF EXISTS pg_temp.tmp_inv_post_lines;
    CREATE TEMP TABLE tmp_inv_post_lines (
        seq_no              SERIAL PRIMARY KEY,
        item_code           VARCHAR(50) NOT NULL,
        warehouse_id        INT NOT NULL,
        bin_id              INT,
        batch_id            BIGINT,
        target_warehouse_id INT,
        target_bin_id       INT,
        uom_code            VARCHAR(20),
        qty_entered         NUMERIC(19,6) NOT NULL,
        qty_base            NUMERIC(19,6),
        unit_cost           NUMERIC(19,6),
        prev_item_qty       NUMERIC(19,6),
        serial_ids          JSONB
    ) ON COMMIT DROP;

    INSERT INTO tmp_inv_post_lines (
        item_code, warehouse_id, bin_id, batch_id,
        target_warehouse_id, target_bin_id, uom_code,
        qty_entered, unit_cost, serial_ids
    )
    SELECT
        elem->>'item_code',
        (elem->>'warehouse_id')::INT,
        NULLIF(elem->>'bin_id', '')::INT,
        NULLIF(elem->>'batch_id', '')::BIGINT,
        NULLIF(elem->>'target_warehouse_id', '')::INT,
        NULLIF(elem->>'target_bin_id', '')::INT,
        NULLIF(elem->>'uom_code', ''),
        (elem->>'qty')::NUMERIC(19,6),
        NULLIF(elem->>'unit_cost', '')::NUMERIC(19,6),
        COALESCE(elem->'serial_ids', '[]'::jsonb)
    FROM jsonb_array_elements(p_lines) AS elem
    ORDER BY
        elem->>'item_code',
        (elem->>'warehouse_id')::INT,
        COALESCE(NULLIF(elem->>'bin_id', '')::INT, 0),
        COALESCE(NULLIF(elem->>'batch_id', '')::BIGINT, 0);

    IF EXISTS (SELECT 1 FROM tmp_inv_post_lines WHERE qty_entered <= 0) THEN
        RAISE EXCEPTION 'InvalidQuantity: todas las líneas deben tener qty > 0.'
              USING ERRCODE = 'P0001';
    END IF;

    IF p_doc_type = 'TRANSFERENCIA' AND EXISTS (
        SELECT 1 FROM tmp_inv_post_lines
         WHERE target_warehouse_id IS NULL
            OR (target_warehouse_id = warehouse_id AND target_bin_id IS NOT DISTINCT FROM bin_id)
    ) THEN
        RAISE EXCEPTION 'InvalidTransfer: cada línea de TRANSFERENCIA requiere destino distinto al origen.'
              USING ERRCODE = 'P0001';
    END IF;

    -- 1) Bloqueo de filas (ID02) y validacion de existencias solo en salidas
    FOR v_line IN SELECT * FROM tmp_inv_post_lines ORDER BY seq_no LOOP
        SELECT * INTO v_item
          FROM erp.item
         WHERE item_code = v_line.item_code;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'ItemNotFound: el artículo % no existe.', v_line.item_code
                  USING ERRCODE = 'P0001';
        END IF;

        -- RN02 / PU02 antes de buscar existencias (integración final): un lote
        -- inexistente debe responder InvalidBatchNumber y no InsufficientStock
        IF v_item.batch_managed AND v_line.batch_id IS NULL THEN
            RAISE EXCEPTION 'InvalidBatchNumber: lote requerido para el artículo %', v_line.item_code
                  USING ERRCODE = 'P0001';
        END IF;
        IF v_line.batch_id IS NOT NULL AND NOT EXISTS (
               SELECT 1 FROM erp.batch b WHERE b.batch_id = v_line.batch_id AND b.item_code = v_line.item_code) THEN
            RAISE EXCEPTION 'InvalidBatchNumber: el lote % no existe o no corresponde al artículo %',
                  v_line.batch_id, v_line.item_code
                  USING ERRCODE = 'P0001';
        END IF;

        -- convertir cantidad a unidad base
        SELECT base_uom INTO v_base_uom
          FROM erp.uom_group
         WHERE uom_group_id = v_item.uom_group_id;

        v_uom_code := COALESCE(v_line.uom_code, v_base_uom);

        IF v_uom_code = v_base_uom THEN
            v_qty_base_abs := v_line.qty_entered;
        ELSIF v_has_fn_uom THEN
            EXECUTE 'SELECT erp.fn_convert_uom($1, $2, $3, $4)'
               INTO v_qty_base_abs
              USING v_line.item_code, v_line.qty_entered, v_uom_code, v_base_uom;
        ELSE
            SELECT factor_to_base INTO v_factor
              FROM erp.uom_conversion
             WHERE uom_group_id = v_item.uom_group_id
               AND uom_code     = v_uom_code;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'InvalidUoM: la unidad % no pertenece al grupo de UoM del artículo %.',
                      v_uom_code, v_line.item_code
                      USING ERRCODE = 'P0001';
            END IF;
            v_qty_base_abs := v_line.qty_entered * v_factor;
        END IF;

        v_signed_qty_base := CASE
            WHEN p_doc_type IN ('ENTRADA', 'DEVOLUCION_ENTRADA') THEN v_qty_base_abs
            ELSE -v_qty_base_abs
        END;

        -- guardamos el stock anterior para calcular promedio movil si entra mercancia
        SELECT COALESCE(SUM(on_hand), 0)
          INTO v_prev_item_qty
          FROM erp.item_stock
         WHERE item_code = v_line.item_code;

        -- si es entrada y no existe registro en stock, lo creamos en 0 para poder bloquearlo
        IF v_signed_qty_base > 0 THEN
            INSERT INTO erp.item_stock (item_code, warehouse_id, bin_id, on_hand)
            VALUES (v_line.item_code, v_line.warehouse_id, v_line.bin_id, 0)
            ON CONFLICT (item_code, warehouse_id, COALESCE(bin_id, 0)) DO NOTHING;

            IF v_line.batch_id IS NOT NULL THEN
                INSERT INTO erp.batch_stock (batch_id, warehouse_id, qty)
                VALUES (v_line.batch_id, v_line.warehouse_id, 0)
                ON CONFLICT (batch_id, warehouse_id) DO NOTHING;
            END IF;
        END IF;

        -- aqui se bloquea la fila para que otra sesion no agarre la misma pieza (ID02)
        SELECT on_hand
          INTO v_cur_on_hand
          FROM erp.item_stock
         WHERE item_code    = v_line.item_code
           AND warehouse_id = v_line.warehouse_id
           AND bin_id IS NOT DISTINCT FROM v_line.bin_id
         FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'InsufficientStock: no existe stock para artículo % en almacén %.',
                  v_line.item_code, v_line.warehouse_id
                  USING ERRCODE = 'P0001';
        END IF;

        -- solo checamos stock suficiente en salidas, no en entradas
        IF v_signed_qty_base < 0 THEN
            IF v_cur_on_hand < v_qty_base_abs THEN
                RAISE EXCEPTION 'InsufficientStock: existencia insuficiente para % en almacén % (disponible=%, requerido=%).',
                      v_line.item_code, v_line.warehouse_id, v_cur_on_hand, v_qty_base_abs
                      USING ERRCODE = 'P0001';
            END IF;

            IF v_line.batch_id IS NOT NULL THEN
                SELECT qty INTO v_cur_batch_qty
                  FROM erp.batch_stock
                 WHERE batch_id     = v_line.batch_id
                   AND warehouse_id = v_line.warehouse_id
                 FOR UPDATE;

                IF NOT FOUND OR v_cur_batch_qty < v_qty_base_abs THEN
                    RAISE EXCEPTION 'InsufficientBatchStock: existencia insuficiente en lote % (disponible=%, requerido=%).',
                          v_line.batch_id, COALESCE(v_cur_batch_qty, 0), v_qty_base_abs
                          USING ERRCODE = 'P0001';
                END IF;
            END IF;
        ELSIF v_line.batch_id IS NOT NULL THEN
            PERFORM 1
              FROM erp.batch_stock
             WHERE batch_id     = v_line.batch_id
               AND warehouse_id = v_line.warehouse_id
             FOR UPDATE;
        END IF;

        -- sacar el costo unitario (si existe fn_issue_cost del integrante 5 la usamos)
        IF v_signed_qty_base > 0 THEN
            v_eff_unit_cost := COALESCE(
                v_line.unit_cost,
                CASE WHEN v_item.costing_method = 'ESTANDAR' THEN v_item.standard_cost ELSE v_item.avg_cost END
            );
        ELSE
            IF v_line.unit_cost IS NOT NULL AND v_line.unit_cost > 0 THEN
                v_eff_unit_cost := v_line.unit_cost;
            ELSIF v_has_fn_issue THEN
                EXECUTE 'SELECT erp.fn_issue_cost($1, $2, $3)'
                   INTO v_issue_total_cost
                  USING v_line.item_code, v_line.warehouse_id, v_qty_base_abs;
                -- fn_issue_cost (181884) regresa el costo TOTAL en los tres métodos
                -- (integración final: antes solo se dividía en FIFO y en promedio/estándar
                --  el total quedaba como costo unitario)
                v_eff_unit_cost := ROUND(v_issue_total_cost / v_qty_base_abs, 6);
            ELSIF v_item.costing_method = 'FIFO' THEN
                -- fallback por si todavia no se carga costing del integrante 5
                v_remaining := v_qty_base_abs;
                v_issue_total_cost := 0;
                FOR v_layer IN
                    SELECT layer_id, qty_remaining, unit_cost
                      FROM erp.cost_layer
                     WHERE item_code    = v_line.item_code
                       AND warehouse_id = v_line.warehouse_id
                       AND qty_remaining > 0
                     ORDER BY received_at ASC, layer_id ASC
                     FOR UPDATE
                LOOP
                    EXIT WHEN v_remaining <= 0;
                    v_take := LEAST(v_layer.qty_remaining, v_remaining);
                    UPDATE erp.cost_layer
                       SET qty_remaining = qty_remaining - v_take
                     WHERE layer_id = v_layer.layer_id;
                    v_issue_total_cost := v_issue_total_cost + (v_take * v_layer.unit_cost);
                    v_remaining := v_remaining - v_take;
                END LOOP;
                IF v_issue_total_cost > 0 THEN
                    v_eff_unit_cost := ROUND(v_issue_total_cost / v_qty_base_abs, 6);
                ELSE
                    v_eff_unit_cost := v_item.avg_cost;
                END IF;
            ELSIF v_item.costing_method = 'ESTANDAR' THEN
                v_eff_unit_cost := v_item.standard_cost;
            ELSE
                v_eff_unit_cost := v_item.avg_cost;
            END IF;
        END IF;

        IF v_eff_unit_cost IS NULL OR v_eff_unit_cost <= 0 THEN
            RAISE EXCEPTION 'InvalidUnitCost: costo unitario debe ser > 0 para artículo %.', v_line.item_code
                  USING ERRCODE = 'P0001';
        END IF;

        UPDATE tmp_inv_post_lines
           SET uom_code      = v_uom_code,
               qty_base      = v_signed_qty_base,
               unit_cost     = v_eff_unit_cost,
               prev_item_qty = v_prev_item_qty
         WHERE seq_no = v_line.seq_no;

        v_line_amount := ROUND(v_qty_base_abs * v_eff_unit_cost, 6);
        v_total_amount := v_total_amount + v_line_amount;
    END LOOP;

    -- 2) Insertar asiento contable y cabecera del documento
    INSERT INTO erp.journal_entry (je_date, memo)
    VALUES (
        CURRENT_DATE,
        COALESCE(p_memo, format('Movimiento de inventario %s', p_doc_type::text))
    )
    RETURNING je_id INTO p_je_id;

    INSERT INTO erp.journal_entry_line (je_id, line_no, account_code, debit, credit)
    VALUES
        (p_je_id, 1, v_debit_acct,  v_total_amount, 0),
        (p_je_id, 2, v_credit_acct, 0,              v_total_amount);

    INSERT INTO erp.inventory_doc (doc_type, doc_date, status, je_id)
    VALUES (p_doc_type, CURRENT_DATE, 'PUBLICADO', p_je_id)
    RETURNING doc_id INTO p_doc_id;

    -- 3) Insertar lineas, series, actualizar stock y capas de costo
    FOR v_line IN SELECT * FROM tmp_inv_post_lines ORDER BY seq_no LOOP
        v_line_no := v_line_no + 1;

        INSERT INTO erp.inventory_doc_line (
            doc_id, line_no, item_code, warehouse_id, bin_id, batch_id,
            uom_code, qty_entered, qty_base, unit_cost
        )
        VALUES (
            p_doc_id, v_line_no, v_line.item_code, v_line.warehouse_id, v_line.bin_id,
            v_line.batch_id, v_line.uom_code, v_line.qty_entered, v_line.qty_base, v_line.unit_cost
        )
        RETURNING line_id INTO v_line_id;

        IF jsonb_typeof(v_line.serial_ids) = 'array' AND jsonb_array_length(v_line.serial_ids) > 0 THEN
            FOR v_serial_id IN SELECT (val)::BIGINT FROM jsonb_array_elements_text(v_line.serial_ids) AS val LOOP
                INSERT INTO erp.inventory_doc_line_serial (line_id, serial_id)
                VALUES (v_line_id, v_serial_id);
            END LOOP;
        END IF;

        UPDATE erp.item_stock
           SET on_hand    = on_hand + v_line.qty_base,
               updated_at = now()
         WHERE item_code    = v_line.item_code
           AND warehouse_id = v_line.warehouse_id
           AND bin_id IS NOT DISTINCT FROM v_line.bin_id;

        IF v_line.batch_id IS NOT NULL THEN
            UPDATE erp.batch_stock
               SET qty = qty + v_line.qty_base
             WHERE batch_id     = v_line.batch_id
               AND warehouse_id = v_line.warehouse_id;
        END IF;

        -- si es entrada, crear capa FIFO y actualizar promedio movil
        IF v_line.qty_base > 0 THEN
            IF v_has_fn_receipt THEN
                EXECUTE 'SELECT erp.fn_receipt_cost($1, $2, $3, $4, $5)'
                  USING v_line.item_code, v_line.warehouse_id, v_line_id, v_line.qty_base, v_line.unit_cost;
            ELSE
                INSERT INTO erp.cost_layer (
                    item_code, warehouse_id, source_line_id,
                    received_at, qty_initial, qty_remaining, unit_cost
                )
                VALUES (
                    v_line.item_code, v_line.warehouse_id, v_line_id,
                    now(), v_line.qty_base, v_line.qty_base, v_line.unit_cost
                );

                UPDATE erp.item
                   SET avg_cost = CASE
                                      WHEN (v_line.prev_item_qty + v_line.qty_base) > 0
                                      THEN ROUND(
                                          ((v_line.prev_item_qty * avg_cost) + (v_line.qty_base * v_line.unit_cost))
                                          / (v_line.prev_item_qty + v_line.qty_base), 6
                                      )
                                      ELSE v_line.unit_cost
                                  END
                 WHERE item_code = v_line.item_code;
            END IF;
        END IF;

        -- en transferencias metemos tambien la linea de entrada en el almacen destino
        IF p_doc_type = 'TRANSFERENCIA' THEN
            v_line_no := v_line_no + 1;

            INSERT INTO erp.item_stock (item_code, warehouse_id, bin_id, on_hand)
            VALUES (v_line.item_code, v_line.target_warehouse_id, v_line.target_bin_id, 0)
            ON CONFLICT (item_code, warehouse_id, COALESCE(bin_id, 0)) DO NOTHING;

            PERFORM 1
              FROM erp.item_stock
             WHERE item_code    = v_line.item_code
               AND warehouse_id = v_line.target_warehouse_id
               AND bin_id IS NOT DISTINCT FROM v_line.target_bin_id
             FOR UPDATE;

            INSERT INTO erp.inventory_doc_line (
                doc_id, line_no, item_code, warehouse_id, bin_id, batch_id,
                uom_code, qty_entered, qty_base, unit_cost
            )
            VALUES (
                p_doc_id, v_line_no, v_line.item_code, v_line.target_warehouse_id, v_line.target_bin_id,
                v_line.batch_id, v_line.uom_code, v_line.qty_entered, abs(v_line.qty_base), v_line.unit_cost
            )
            RETURNING line_id INTO v_line_id;

            -- las mismas series entran al almacén destino (integración final: sin esto la
            -- línea destino de un artículo seriado no tenía series y PF02 la rechazaba)
            IF jsonb_typeof(v_line.serial_ids) = 'array' AND jsonb_array_length(v_line.serial_ids) > 0 THEN
                FOR v_serial_id IN SELECT (val)::BIGINT FROM jsonb_array_elements_text(v_line.serial_ids) AS val LOOP
                    INSERT INTO erp.inventory_doc_line_serial (line_id, serial_id)
                    VALUES (v_line_id, v_serial_id);
                END LOOP;
            END IF;

            UPDATE erp.item_stock
               SET on_hand    = on_hand + abs(v_line.qty_base),
                   updated_at = now()
             WHERE item_code    = v_line.item_code
               AND warehouse_id = v_line.target_warehouse_id
               AND bin_id IS NOT DISTINCT FROM v_line.target_bin_id;

            IF v_line.batch_id IS NOT NULL THEN
                INSERT INTO erp.batch_stock (batch_id, warehouse_id, qty)
                VALUES (v_line.batch_id, v_line.target_warehouse_id, 0)
                ON CONFLICT (batch_id, warehouse_id) DO NOTHING;

                UPDATE erp.batch_stock
                   SET qty = qty + abs(v_line.qty_base)
                 WHERE batch_id     = v_line.batch_id
                   AND warehouse_id = v_line.target_warehouse_id;
            END IF;

            INSERT INTO erp.cost_layer (
                item_code, warehouse_id, source_line_id,
                received_at, qty_initial, qty_remaining, unit_cost
            )
            VALUES (
                v_line.item_code, v_line.target_warehouse_id, v_line_id,
                now(), abs(v_line.qty_base), abs(v_line.qty_base), v_line.unit_cost
            );
        END IF;
    END LOOP;

    -- 4) Forzar los triggers diferidos antes de salir (si algo falla se hace rollback de todo)
    SET CONSTRAINTS ALL IMMEDIATE;
END $$;

-- Procedimiento para revertir un documento: crea REVERSION con lineas invertidas,
-- genera asiento espejo y marca el original como CANCELADO
CREATE OR REPLACE PROCEDURE erp.sp_reverse_inventory_doc(
    p_doc_id                 BIGINT,
    p_memo                   VARCHAR(255) DEFAULT NULL,
    INOUT p_reversal_doc_id  BIGINT DEFAULT NULL,
    INOUT p_reversal_je_id   BIGINT DEFAULT NULL
)
LANGUAGE plpgsql AS $$
DECLARE
    v_orig_doc      erp.inventory_doc%ROWTYPE;
    v_line          RECORD;
    v_je_line       RECORD;
    v_inv_qty_base  NUMERIC(19,6);
    v_cur_on_hand   NUMERIC(19,6);
    v_cur_batch_qty NUMERIC(19,6);
    v_new_line_id   BIGINT;
    v_remaining     NUMERIC(19,6);
    v_take          NUMERIC(19,6);
    v_layer         RECORD;
BEGIN
    SET CONSTRAINTS ALL DEFERRED;   -- (integración final) ver sp_post_inventory_movement

    -- bloqueamos el documento original para que no lo reviertan dos veces al mismo tiempo
    SELECT * INTO v_orig_doc
      FROM erp.inventory_doc
     WHERE doc_id = p_doc_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'DocumentNotFound: no existe inventory_doc con doc_id=%.', p_doc_id
              USING ERRCODE = 'P0001';
    END IF;

    IF v_orig_doc.doc_type = 'REVERSION' THEN
        RAISE EXCEPTION 'InvalidReversal: el documento % ya es una REVERSION.', p_doc_id
              USING ERRCODE = 'P0001';
    END IF;

    IF v_orig_doc.status = 'CANCELADO' THEN
        RAISE EXCEPTION 'AlreadyCancelled: el documento % ya se encuentra CANCELADO.', p_doc_id
              USING ERRCODE = 'P0001';
    END IF;

    -- revisar stock antes de invertir (por si queremos revertir una entrada que ya se vendio)
    FOR v_line IN
        SELECT *
          FROM erp.inventory_doc_line
         WHERE doc_id = p_doc_id
         ORDER BY item_code, warehouse_id, COALESCE(bin_id, 0), COALESCE(batch_id, 0), line_no
    LOOP
        v_inv_qty_base := -v_line.qty_base;

        SELECT on_hand INTO v_cur_on_hand
          FROM erp.item_stock
         WHERE item_code    = v_line.item_code
           AND warehouse_id = v_line.warehouse_id
           AND bin_id IS NOT DISTINCT FROM v_line.bin_id
         FOR UPDATE;

        IF v_inv_qty_base < 0 AND (v_cur_on_hand IS NULL OR v_cur_on_hand < abs(v_inv_qty_base)) THEN
            RAISE EXCEPTION 'InsufficientStockForReversal: existencia insuficiente para revertir artículo % en almacén %.',
                  v_line.item_code, v_line.warehouse_id
                  USING ERRCODE = 'P0001';
        END IF;

        IF v_line.batch_id IS NOT NULL THEN
            SELECT qty INTO v_cur_batch_qty
              FROM erp.batch_stock
             WHERE batch_id     = v_line.batch_id
               AND warehouse_id = v_line.warehouse_id
             FOR UPDATE;

            IF v_inv_qty_base < 0 AND (v_cur_batch_qty IS NULL OR v_cur_batch_qty < abs(v_inv_qty_base)) THEN
                RAISE EXCEPTION 'InsufficientBatchStockForReversal: lote % sin existencia suficiente para revertir.',
                      v_line.batch_id
                      USING ERRCODE = 'P0001';
            END IF;
        END IF;
    END LOOP;

    -- asiento espejo (volteamos debit y credit)
    INSERT INTO erp.journal_entry (je_date, memo)
    VALUES (
        CURRENT_DATE,
        COALESCE(p_memo, format('Asiento espejo de reversión del documento #%s', p_doc_id))
    )
    RETURNING je_id INTO p_reversal_je_id;

    FOR v_je_line IN
        SELECT line_no, account_code, debit, credit
          FROM erp.journal_entry_line
         WHERE je_id = v_orig_doc.je_id
         ORDER BY line_no
    LOOP
        INSERT INTO erp.journal_entry_line (je_id, line_no, account_code, debit, credit)
        VALUES (
            p_reversal_je_id,
            v_je_line.line_no,
            v_je_line.account_code,
            v_je_line.credit,
            v_je_line.debit
        );
    END LOOP;

    -- creamos el documento de reversion apuntando al original
    INSERT INTO erp.inventory_doc (doc_type, doc_date, status, reversal_of_doc_id, je_id)
    VALUES ('REVERSION', CURRENT_DATE, 'PUBLICADO', p_doc_id, p_reversal_je_id)
    RETURNING doc_id INTO p_reversal_doc_id;

    -- lineas invertidas y regresamos el stock a como estaba
    FOR v_line IN
        SELECT *
          FROM erp.inventory_doc_line
         WHERE doc_id = p_doc_id
         ORDER BY line_no
    LOOP
        v_inv_qty_base := -v_line.qty_base;

        INSERT INTO erp.inventory_doc_line (
            doc_id, line_no, item_code, warehouse_id, bin_id, batch_id,
            uom_code, qty_entered, qty_base, unit_cost
        )
        VALUES (
            p_reversal_doc_id, v_line.line_no, v_line.item_code, v_line.warehouse_id,
            v_line.bin_id, v_line.batch_id, v_line.uom_code, v_line.qty_entered,
            v_inv_qty_base, v_line.unit_cost
        )
        RETURNING line_id INTO v_new_line_id;

        INSERT INTO erp.inventory_doc_line_serial (line_id, serial_id)
        SELECT v_new_line_id, serial_id
          FROM erp.inventory_doc_line_serial
         WHERE line_id = v_line.line_id;

        UPDATE erp.item_stock
           SET on_hand    = on_hand + v_inv_qty_base,
               updated_at = now()
         WHERE item_code    = v_line.item_code
           AND warehouse_id = v_line.warehouse_id
           AND bin_id IS NOT DISTINCT FROM v_line.bin_id;

        IF v_line.batch_id IS NOT NULL THEN
            UPDATE erp.batch_stock
               SET qty = qty + v_inv_qty_base
             WHERE batch_id     = v_line.batch_id
               AND warehouse_id = v_line.warehouse_id;
        END IF;

        -- ajustar las capas FIFO segun si estamos regresando salida o quitando entrada
        IF v_inv_qty_base > 0 THEN
            INSERT INTO erp.cost_layer (
                item_code, warehouse_id, source_line_id,
                received_at, qty_initial, qty_remaining, unit_cost
            )
            VALUES (
                v_line.item_code, v_line.warehouse_id, v_new_line_id,
                now(), v_inv_qty_base, v_inv_qty_base, v_line.unit_cost
            );
        ELSE
            v_remaining := abs(v_inv_qty_base);
            FOR v_layer IN
                SELECT layer_id, qty_remaining
                  FROM erp.cost_layer
                 WHERE item_code    = v_line.item_code
                   AND warehouse_id = v_line.warehouse_id
                   AND qty_remaining > 0
                 ORDER BY (source_line_id = v_line.line_id) DESC, received_at DESC, layer_id DESC
                 FOR UPDATE
            LOOP
                EXIT WHEN v_remaining <= 0;
                v_take := LEAST(v_layer.qty_remaining, v_remaining);
                UPDATE erp.cost_layer
                   SET qty_remaining = qty_remaining - v_take
                 WHERE layer_id = v_layer.layer_id;
                v_remaining := v_remaining - v_take;
            END LOOP;
        END IF;
    END LOOP;

    -- ahora si marcamos el original como CANCELADO (ya existe su REVERSION)
    UPDATE erp.inventory_doc
       SET status = 'CANCELADO'
     WHERE doc_id = p_doc_id;

    SET CONSTRAINTS ALL IMMEDIATE;
END $$;
