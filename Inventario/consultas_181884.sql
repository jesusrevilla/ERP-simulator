-- Consultas de precios, margenes, valor de inventario y alertas
-- Matricula: 181884

SET search_path = erp, public;

-- 1. Precio final de un articulo para un cliente (lista + mejor descuento vigente)
-- (descomentar el WHERE para consultar un cliente/articulo/lista en particular)
WITH descuentos_vigentes AS (
    SELECT
        dg.discount_group_id,
        dg.name,
        dg.discount_pct,
        dgi.item_code,
        dgp.partner_code
    FROM erp.discount_group dg
    LEFT JOIN erp.discount_group_item    dgi ON dgi.discount_group_id = dg.discount_group_id
    LEFT JOIN erp.discount_group_partner dgp ON dgp.discount_group_id = dg.discount_group_id
    WHERE (dg.valid_from IS NULL OR dg.valid_from <= CURRENT_DATE)
      AND (dg.valid_to   IS NULL OR dg.valid_to   >= CURRENT_DATE)
)
SELECT
    bp.partner_code                                                            AS cliente,
    bp.name                                                                    AS nombre_cliente,
    pl.name                                                                    AS lista_precios,
    ip.item_code                                                               AS articulo,
    i.description                                                              AS descripcion,
    ip.price                                                                   AS precio_lista,
    COALESCE(MAX(dv.discount_pct), 0)                                          AS descuento_pct,
    ROUND(ip.price * (1 - COALESCE(MAX(dv.discount_pct), 0) / 100.0), 4)       AS precio_final
FROM erp.business_partner bp
CROSS JOIN erp.item_price ip
JOIN erp.price_list pl ON pl.price_list_id = ip.price_list_id
JOIN erp.item       i  ON i.item_code      = ip.item_code
LEFT JOIN descuentos_vigentes dv
       ON (dv.item_code = ip.item_code OR dv.partner_code = bp.partner_code)
WHERE bp.is_customer = TRUE
-- AND bp.partner_code = 'CLI-001'
-- AND ip.item_code    = 'ART-FIFO-01'
-- AND pl.price_list_id = 1
GROUP BY bp.partner_code, bp.name, pl.name, ip.item_code, i.description, ip.price
ORDER BY bp.partner_code, pl.name, ip.item_code;


-- 2. Margen por articulo: precio de lista vs costo valuado segun metodo de costeo
WITH costo_fifo AS (
    SELECT
        item_code,
        CASE
            WHEN SUM(qty_remaining) > 0
            THEN ROUND(SUM(qty_remaining * unit_cost) / SUM(qty_remaining), 6)
            ELSE 0
        END AS fifo_unit_cost
    FROM erp.cost_layer
    WHERE qty_remaining > 0
    GROUP BY item_code
),
costo_actual AS (
    SELECT
        i.item_code,
        i.description,
        i.costing_method,
        CASE
            WHEN i.costing_method = 'FIFO'           THEN COALESCE(NULLIF(cf.fifo_unit_cost, 0), i.avg_cost)
            WHEN i.costing_method = 'PROMEDIO_MOVIL' THEN i.avg_cost
            WHEN i.costing_method = 'ESTANDAR'       THEN i.standard_cost
        END AS costo_valuado
    FROM erp.item i
    LEFT JOIN costo_fifo cf ON cf.item_code = i.item_code
    WHERE i.is_inventory_item = TRUE
)
SELECT
    pl.name                                                                     AS lista_precios,
    ca.item_code                                                                AS articulo,
    ca.description                                                              AS descripcion,
    ca.costing_method                                                           AS metodo_costeo,
    ip.price                                                                    AS precio_venta,
    ca.costo_valuado                                                            AS costo_valuado,
    ROUND(ip.price - ca.costo_valuado, 4)                                       AS margen_unitario,
    CASE
        WHEN ip.price > 0
        THEN ROUND(((ip.price - ca.costo_valuado) / ip.price) * 100.0, 2)
        ELSE 0
    END                                                                         AS margen_pct
FROM erp.item_price ip
JOIN erp.price_list pl ON pl.price_list_id = ip.price_list_id
JOIN costo_actual   ca ON ca.item_code     = ip.item_code
ORDER BY pl.price_list_id, margen_pct ASC;


-- 3. Valor del inventario por almacen y por metodo de costeo
WITH valor_fifo AS (
    SELECT
        warehouse_id,
        item_code,
        SUM(qty_remaining)               AS qty_fifo,
        SUM(qty_remaining * unit_cost)   AS val_fifo
    FROM erp.cost_layer
    WHERE qty_remaining > 0
    GROUP BY warehouse_id, item_code
),
stock_por_almacen AS (
    SELECT
        warehouse_id,
        item_code,
        SUM(on_hand) AS on_hand
    FROM erp.item_stock
    GROUP BY warehouse_id, item_code
)
SELECT
    w.code                                                                      AS almacen,
    w.name                                                                      AS nombre_almacen,
    i.costing_method                                                            AS metodo_costeo,
    COUNT(DISTINCT s.item_code)                                                 AS articulos,
    ROUND(SUM(s.on_hand), 4)                                                    AS unidades_totales,
    ROUND(SUM(
        CASE
            WHEN i.costing_method = 'FIFO'           THEN COALESCE(vf.val_fifo, s.on_hand * i.avg_cost)
            WHEN i.costing_method = 'PROMEDIO_MOVIL' THEN s.on_hand * i.avg_cost
            WHEN i.costing_method = 'ESTANDAR'       THEN s.on_hand * i.standard_cost
        END
    ), 2)                                                                       AS valor_inventario
FROM stock_por_almacen s
JOIN erp.warehouse w  ON w.warehouse_id = s.warehouse_id
JOIN erp.item      i  ON i.item_code    = s.item_code
LEFT JOIN valor_fifo vf
       ON vf.warehouse_id = s.warehouse_id AND vf.item_code = s.item_code
WHERE s.on_hand > 0
GROUP BY w.code, w.name, i.costing_method
ORDER BY w.code, i.costing_method;


-- 4. Productos mas vendidos y su margen real
WITH precio_venta_prom AS (
    SELECT
        item_code,
        ROUND(SUM(qty * unit_price) / NULLIF(SUM(qty), 0), 6) AS precio_prom_so
    FROM erp.sales_order_line
    GROUP BY item_code
),
precio_base AS (
    SELECT
        ip.item_code,
        MIN(ip.price) AS precio_base_ref
    FROM erp.item_price ip
    JOIN erp.price_list pl ON pl.price_list_id = ip.price_list_id
    WHERE pl.base_list_id IS NULL
    GROUP BY ip.item_code
)
SELECT
    l.item_code                                                                 AS articulo,
    i.description                                                               AS descripcion,
    ROUND(SUM(abs(l.qty_base)), 4)                                              AS unidades_vendidas,
    ROUND(SUM(abs(l.qty_base) * COALESCE(pv.precio_prom_so, pb.precio_base_ref, 0)), 2) AS venta_estimada,
    ROUND(SUM(abs(l.qty_base) * l.unit_cost), 2)                                AS costo_total,
    ROUND(
        SUM(abs(l.qty_base) * COALESCE(pv.precio_prom_so, pb.precio_base_ref, 0))
        - SUM(abs(l.qty_base) * l.unit_cost),
        2
    )                                                                           AS margen_bruto
FROM erp.inventory_doc_line l
JOIN erp.inventory_doc d ON d.doc_id    = l.doc_id
JOIN erp.item          i ON i.item_code = l.item_code
LEFT JOIN precio_venta_prom pv ON pv.item_code = l.item_code
LEFT JOIN precio_base       pb ON pb.item_code = l.item_code
WHERE d.doc_type = 'SALIDA'
  AND d.status   = 'PUBLICADO'
GROUP BY l.item_code, i.description
ORDER BY unidades_vendidas DESC, margen_bruto DESC;


-- 5. Articulos con precio por debajo del costo (alerta para el agente de precios)
WITH costo_fifo AS (
    SELECT
        item_code,
        CASE
            WHEN SUM(qty_remaining) > 0
            THEN ROUND(SUM(qty_remaining * unit_cost) / SUM(qty_remaining), 6)
            ELSE 0
        END AS fifo_unit_cost
    FROM erp.cost_layer
    WHERE qty_remaining > 0
    GROUP BY item_code
),
costo_actual AS (
    SELECT
        i.item_code,
        i.description,
        i.costing_method,
        CASE
            WHEN i.costing_method = 'FIFO'           THEN COALESCE(NULLIF(cf.fifo_unit_cost, 0), i.avg_cost)
            WHEN i.costing_method = 'PROMEDIO_MOVIL' THEN i.avg_cost
            WHEN i.costing_method = 'ESTANDAR'       THEN i.standard_cost
        END AS costo_valuado
    FROM erp.item i
    LEFT JOIN costo_fifo cf ON cf.item_code = i.item_code
    WHERE i.is_inventory_item = TRUE
)
SELECT
    pl.name                                                                     AS lista_precios,
    ca.item_code                                                                AS articulo,
    ca.description                                                              AS descripcion,
    ca.costing_method                                                           AS metodo_costeo,
    ip.price                                                                    AS precio_actual,
    ca.costo_valuado                                                            AS costo_valuado,
    ROUND(ca.costo_valuado - ip.price, 4)                                       AS perdida_por_unidad,
    'PRECIO_BAJO_COSTO'                                                         AS alerta
FROM erp.item_price ip
JOIN erp.price_list pl ON pl.price_list_id = ip.price_list_id
JOIN costo_actual   ca ON ca.item_code     = ip.item_code
WHERE ca.costo_valuado > 0
  AND ip.price < ca.costo_valuado
ORDER BY perdida_por_unidad DESC;
