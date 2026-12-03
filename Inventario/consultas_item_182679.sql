-- =============================================================================
-- Consultas esperadas - Modelo de Inventarios ERP (matrícula 182679)
-- Ejecutar sobre datos_prueba_182679.sql. En psql:  \set codigo A1
-- =============================================================================

-- C1. Artículos activos por comportamiento (venta / compra / inventario)
SELECT codigo, descripcion,
       CASE WHEN es_de_venta   THEN 'SI' ELSE 'NO' END AS venta,
       CASE WHEN es_de_compra  THEN 'SI' ELSE 'NO' END AS compra,
       CASE WHEN es_inventario THEN 'SI' ELSE 'NO' END AS inventario
  FROM item
 WHERE activo
 ORDER BY codigo;

-- C1b. Conteo por comportamiento
SELECT count(*) FILTER (WHERE es_de_venta)   AS de_venta,
       count(*) FILTER (WHERE es_de_compra)  AS de_compra,
       count(*) FILTER (WHERE es_inventario) AS de_inventario
  FROM item WHERE activo;

-- C2. Artículos gestionados por lote o por serie
SELECT codigo, descripcion,
       CASE WHEN es_por_lotes THEN 'LOTE' ELSE 'SERIE' END AS trazabilidad
  FROM item
 WHERE activo AND (es_por_lotes OR es_por_serie)
 ORDER BY trazabilidad, codigo;

-- C3a. Calidad de datos: artículos ESTANDAR con costo_estandar = 0
SELECT codigo, descripcion, costo_estandar
  FROM item
 WHERE metodo_contable = 'ESTANDAR' AND costo_estandar = 0 AND activo;

-- C3b. Calidad de datos: grupos sin conversiones (solo tienen la unidad base)
SELECT g.udm_id, g.name, g.unidad_base, count(c.*) AS unidades
  FROM udm g
  LEFT JOIN udm_conversiones c USING (udm_id)
 GROUP BY g.udm_id, g.name, g.unidad_base
HAVING count(c.*) <= 1;

-- C3c. Calidad de datos: grupos sin ningún artículo
SELECT g.udm_id, g.name
  FROM udm g
  LEFT JOIN item i ON i.udm_id = g.udm_id
 WHERE i.codigo IS NULL;

-- C4. Tabla de equivalencias de un artículo (1 CAJA = 50 PZA, etc.)
SELECT format('1 %s = %s %s', c.udm_codigo, trim_scale(c.factor_a_base), g.unidad_base) AS equivalencia
  FROM item i
  JOIN udm g      ON g.udm_id = i.udm_id
  JOIN udm_conversiones c ON c.udm_id = g.udm_id
 WHERE i.codigo = :'codigo'
 ORDER BY c.factor_a_base DESC;

-- C5. Uso de la función de conversión (PU03)
SELECT fn_convert_uom('A1', 2.5, 'CAJA', 'PZA') AS caja_a_pza,   -- 125.000000
       fn_convert_uom('A1', 7,   'PZA',  'CAJA') AS pza_a_caja;  -- 0.140000

-- C6. Abastecimiento: comparar compras en cajas contra ventas en piezas
--     (ejemplo con valores directos; los agentes lo llamarán con datos de OC / PV)
SELECT fn_convert_uom('A1', 10, 'CAJA', 'PZA')  AS comprado_en_pza,
       480                                       AS vendido_en_pza,
       fn_convert_uom('A1', 10, 'CAJA', 'PZA') - 480 AS saldo_pza;

-- C7. Artículos cuya trazabilidad/unidad todavía se puede cambiar (sin movimientos)
SELECT codigo FROM item WHERE NOT fn_item_has_movements(codigo) ORDER BY codigo;

-- C8. Las mismas consultas a través de las vistas (vistas_item_182679.sql)
SELECT * FROM v_item_activos ORDER BY codigo;
SELECT * FROM v_calidad_datos_item;
SELECT equivalencia FROM v_item_equivalencias WHERE codigo = :'codigo' ORDER BY factor_a_base DESC;