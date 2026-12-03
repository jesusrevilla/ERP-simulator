-- Demostracion pricing. Requiere erp.item(item_code) existente.
INSERT INTO erp.price_list(list_code,list_name) VALUES('BASE-182843','Lista base demo')
ON CONFLICT(list_code) DO NOTHING;
INSERT INTO erp.price_list(list_code,list_name,base_list_id,factor)
SELECT 'DERIVADA-182843','Lista derivada demo',price_list_id,0.90
FROM erp.price_list WHERE list_code='BASE-182843'
ON CONFLICT(list_code) DO NOTHING;
INSERT INTO erp.item_price(price_list_id,item_code,price,is_manual)
SELECT p.price_list_id,i.item_code,100,FALSE
FROM erp.price_list p CROSS JOIN erp.item i
WHERE p.list_code='BASE-182843'
ON CONFLICT(price_list_id,item_code) DO NOTHING;
CALL erp.sp_recalc_price_list((SELECT price_list_id FROM erp.price_list WHERE list_code='BASE-182843'));
