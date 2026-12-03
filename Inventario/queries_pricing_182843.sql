-- Precio final con descuento vigente
SELECT erp.fn_final_item_price_182843(:'item_code', :'partner_code', :'price_list_code', CURRENT_DATE);

-- Margen por articulo y lista, contra costo de referencia
SELECT i.item_code,pl.list_code,ip.price,
 CASE i.costing_method
  WHEN 'PROMEDIO_MOVIL' THEN i.avg_cost WHEN 'ESTANDAR' THEN i.standard_cost
  WHEN 'FIFO' THEN (SELECT cl.unit_cost FROM erp.cost_layer cl WHERE cl.item_id=i.item_id AND cl.qty_remaining>0 ORDER BY cl.received_at,cl.cost_layer_id LIMIT 1)
 END AS costo_referencia
FROM erp.item i JOIN erp.item_price ip ON ip.item_code=i.item_code
JOIN erp.price_list pl USING(price_list_id);

-- Valuacion por almacen
SELECT i.item_code,w.warehouse_code,i.costing_method,SUM(cl.qty_remaining) unidades,
 SUM(cl.qty_remaining*CASE i.costing_method WHEN 'PROMEDIO_MOVIL' THEN i.avg_cost WHEN 'ESTANDAR' THEN i.standard_cost ELSE cl.unit_cost END) valor_inventario
FROM erp.cost_layer cl JOIN erp.item i USING(item_id) JOIN erp.warehouse w USING(warehouse_id)
GROUP BY i.item_code,w.warehouse_code,i.costing_method;

-- Productos con precio bajo costo de referencia
SELECT i.item_code,pl.list_code,ip.price
FROM erp.item i JOIN erp.item_price ip ON ip.item_code=i.item_code
JOIN erp.price_list pl USING(price_list_id)
WHERE ip.price<CASE i.costing_method
 WHEN 'PROMEDIO_MOVIL' THEN i.avg_cost WHEN 'ESTANDAR' THEN i.standard_cost
 WHEN 'FIFO' THEN COALESCE((SELECT cl.unit_cost FROM erp.cost_layer cl WHERE cl.item_id=i.item_id AND cl.qty_remaining>0 ORDER BY cl.received_at,cl.cost_layer_id LIMIT 1),0)
END;
