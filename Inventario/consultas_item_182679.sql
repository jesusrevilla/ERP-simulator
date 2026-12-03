-- =============================================================================
-- Consultas esperadas - Modelo de Inventarios ERP (matrícula 182679)
-- Integración final: nombres alineados al esquema canónico (erp.item, erp.uom_group, erp.uom_conversion)
SET search_path = erp, public;
-- Ejecutar sobre 99_seeds.sql. En psql:  \set codigo ART-PROM-01
-- =============================================================================

-- C1. Artículos activos por comportamiento (venta / compra / inventario)
SELECT item_code, description,
       CASE WHEN is_sales_item   THEN 'SI' ELSE 'NO' END AS venta,
       CASE WHEN is_purchase_item  THEN 'SI' ELSE 'NO' END AS compra,
       CASE WHEN is_inventory_item THEN 'SI' ELSE 'NO' END AS inventario
  FROM item
 WHERE active
 ORDER BY item_code;

-- C1b. Conteo por comportamiento
SELECT count(*) FILTER (WHERE is_sales_item)   AS de_venta,
       count(*) FILTER (WHERE is_purchase_item)  AS de_compra,
       count(*) FILTER (WHERE is_inventory_item) AS de_inventario
  FROM item WHERE active;

-- C2. Artículos gestionados por lote o por serie
SELECT item_code, description,
       CASE WHEN batch_managed THEN 'LOTE' ELSE 'SERIE' END AS trazabilidad
  FROM item
 WHERE active AND (batch_managed OR serial_managed)
 ORDER BY trazabilidad, item_code;

-- C3a. Calidad de datos: artículos ESTANDAR con standard_cost = 0
SELECT item_code, description, standard_cost
  FROM item
 WHERE costing_method = 'ESTANDAR' AND standard_cost = 0 AND active;

-- C3b. Calidad de datos: grupos sin conversiones (solo tienen la unidad base)
SELECT g.uom_group_id, g.name, g.base_uom, count(c.*) AS unidades
  FROM uom_group g
  LEFT JOIN uom_conversion c USING (uom_group_id)
 GROUP BY g.uom_group_id, g.name, g.base_uom
HAVING count(c.*) <= 1;

-- C3c. Calidad de datos: grupos sin ningún artículo
SELECT g.uom_group_id, g.name
  FROM uom_group g
  LEFT JOIN item i ON i.uom_group_id = g.uom_group_id
 WHERE i.item_code IS NULL;

-- C4. Tabla de equivalencias de un artículo (1 CAJA = 50 PZA, etc.)
SELECT format('1 %s = %s %s', c.uom_code, trim_scale(c.factor_to_base), g.base_uom) AS equivalencia
  FROM item i
  JOIN uom_group g      ON g.uom_group_id = i.uom_group_id
  JOIN uom_conversion c ON c.uom_group_id = g.uom_group_id
 WHERE i.item_code = :'codigo'
 ORDER BY c.factor_to_base DESC;

-- C5. Uso de la función de conversión (PU03)
SELECT fn_convert_uom('ART-PROM-01', 2.5, 'CAJA', 'PZA') AS caja_a_pza,   -- 25.000000 (1 CAJA = 10 PZA en los seeds)
       fn_convert_uom('ART-PROM-01', 7,   'PZA',  'CAJA') AS pza_a_caja;  -- 0.700000

-- C6. Abastecimiento: comparar compras en cajas contra ventas en piezas
--     (ejemplo con valores directos; los agentes lo llamarán con datos de OC / PV)
SELECT fn_convert_uom('ART-PROM-01', 10, 'CAJA', 'PZA')  AS comprado_en_pza,
       80                                        AS vendido_en_pza,
       fn_convert_uom('ART-PROM-01', 10, 'CAJA', 'PZA') - 80 AS saldo_pza;

-- C7. Artículos cuya trazabilidad/unidad todavía se puede cambiar (sin movimientos)
SELECT item_code FROM item WHERE NOT fn_item_has_movements(item_code) ORDER BY item_code;
