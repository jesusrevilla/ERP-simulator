-- Funciones de valuacion de costos: FIFO, PROMEDIO_MOVIL y ESTANDAR
-- Se integran con sp_post_inventory_movement (componente 182134)
-- Matricula: 181884

SET search_path = erp, public;

-- Se llama en cada entrada de inventario:
-- 1) crea la capa en cost_layer (para FIFO)
-- 2) recalcula item.avg_cost = (q0*c0 + q1*c1) / (q0 + q1)
-- Devuelve el nuevo avg_cost del articulo
CREATE OR REPLACE FUNCTION erp.fn_receipt_cost(
    p_item_code      VARCHAR,
    p_warehouse_id   INT,
    p_source_line_id BIGINT,
    p_qty            NUMERIC,
    p_unit_cost      NUMERIC
)
RETURNS NUMERIC(19,6)
LANGUAGE plpgsql AS $$
DECLARE
    v_item       erp.item%ROWTYPE;
    v_stock_qty  NUMERIC(19,6);
    v_layer_qty  NUMERIC(19,6);
    v_q0         NUMERIC(19,6);
    v_new_avg    NUMERIC(19,6);
BEGIN
    IF p_qty IS NULL OR p_qty <= 0 THEN
        RAISE EXCEPTION 'InvalidQuantity: la cantidad de entrada debe ser mayor a 0'
              USING ERRCODE = 'P0001';
    END IF;

    IF p_unit_cost IS NULL OR p_unit_cost < 0 THEN
        RAISE EXCEPTION 'InvalidUnitCost: el costo unitario no puede ser negativo'
              USING ERRCODE = 'P0001';
    END IF;

    -- bloqueamos el item para que dos entradas concurrentes no pisen el calculo de avg_cost
    SELECT * INTO v_item
      FROM erp.item
     WHERE item_code = p_item_code
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'ItemNotFound: no existe el articulo %', p_item_code
              USING ERRCODE = 'P0001';
    END IF;

    -- sacamos la cantidad previa q0 antes de esta entrada:
    -- si item_stock ya fue actualizado por sp_post_inventory_movement le restamos p_qty;
    -- si se llama en pruebas unitarias sin mover item_stock usamos las capas previas
    SELECT COALESCE(SUM(on_hand), 0)
      INTO v_stock_qty
      FROM erp.item_stock
     WHERE item_code = p_item_code;

    SELECT COALESCE(SUM(qty_remaining), 0)
      INTO v_layer_qty
      FROM erp.cost_layer
     WHERE item_code = p_item_code
       AND qty_remaining > 0;

    IF v_stock_qty >= p_qty THEN
        v_q0 := v_stock_qty - p_qty;
    ELSE
        v_q0 := v_layer_qty;
    END IF;

    -- registrar capa FIFO (si viene source_line_id valido)
    IF p_source_line_id IS NOT NULL THEN
        INSERT INTO erp.cost_layer (
            item_code, warehouse_id, source_line_id,
            received_at, qty_initial, qty_remaining, unit_cost
        )
        VALUES (
            p_item_code, p_warehouse_id, p_source_line_id,
            now(), p_qty, p_qty, p_unit_cost
        );
    END IF;

    -- formula de promedio movil: (q0 * c0 + q1 * c1) / (q0 + q1)
    v_new_avg := ROUND(
        ((v_q0 * v_item.avg_cost) + (p_qty * p_unit_cost)) / (v_q0 + p_qty),
        6
    );

    UPDATE erp.item
       SET avg_cost = v_new_avg
     WHERE item_code = p_item_code;

    RETURN v_new_avg;
END $$;


-- Se llama en cada salida de inventario.
-- Regresa el costo TOTAL de las p_qty unidades que salen segun item.costing_method:
--   FIFO           -> consume cost_layer de la mas vieja a la mas nueva (received_at ASC)
--   PROMEDIO_MOVIL -> p_qty * item.avg_cost
--   ESTANDAR       -> p_qty * item.standard_cost
CREATE OR REPLACE FUNCTION erp.fn_issue_cost(
    p_item_code    VARCHAR,
    p_warehouse_id INT,
    p_qty          NUMERIC
)
RETURNS NUMERIC(19,6)
LANGUAGE plpgsql AS $$
DECLARE
    v_item       erp.item%ROWTYPE;
    v_remaining  NUMERIC(19,6);
    v_take       NUMERIC(19,6);
    v_total_cost NUMERIC(19,6) := 0;
    v_layer      RECORD;
BEGIN
    IF p_qty IS NULL OR p_qty <= 0 THEN
        RAISE EXCEPTION 'InvalidQuantity: la cantidad de salida debe ser mayor a 0'
              USING ERRCODE = 'P0001';
    END IF;

    SELECT * INTO v_item
      FROM erp.item
     WHERE item_code = p_item_code;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'ItemNotFound: no existe el articulo %', p_item_code
              USING ERRCODE = 'P0001';
    END IF;

    IF v_item.costing_method = 'FIFO' THEN
        v_remaining := p_qty;

        FOR v_layer IN
            SELECT layer_id, qty_remaining, unit_cost
              FROM erp.cost_layer
             WHERE item_code    = p_item_code
               AND warehouse_id = p_warehouse_id
               AND qty_remaining > 0
             ORDER BY received_at ASC, layer_id ASC
             FOR UPDATE
        LOOP
            EXIT WHEN v_remaining <= 0;

            v_take := LEAST(v_layer.qty_remaining, v_remaining);

            UPDATE erp.cost_layer
               SET qty_remaining = qty_remaining - v_take
             WHERE layer_id = v_layer.layer_id;

            v_total_cost := v_total_cost + (v_take * v_layer.unit_cost);
            v_remaining  := v_remaining - v_take;
        END LOOP;

        IF v_remaining > 0 THEN
            RAISE EXCEPTION 'InsufficientCostLayers: faltan % unidades en capas FIFO para % en almacen %',
                  v_remaining, p_item_code, p_warehouse_id
                  USING ERRCODE = 'P0001';
        END IF;

        RETURN ROUND(v_total_cost, 6);

    ELSIF v_item.costing_method = 'PROMEDIO_MOVIL' THEN
        RETURN ROUND(p_qty * v_item.avg_cost, 6);

    ELSIF v_item.costing_method = 'ESTANDAR' THEN
        RETURN ROUND(p_qty * v_item.standard_cost, 6);
    END IF;

    RAISE EXCEPTION 'InvalidCostingMethod: metodo no soportado (%)', v_item.costing_method
          USING ERRCODE = 'P0001';
END $$;
