-- Vistas del componente Modelo de Inventarios ERP
-- Autor     : Alejandro Dominguez 182679

-- Requiere  : tablas_item_182679.sql y uom_functions_182679.sql
-- Uso       : lectura directa por los demás componentes y por los agentes del ERP.

-- V1. Artículos activos con su comportamiento, trazabilidad y unidad base
CREATE OR REPLACE VIEW v_item_activos AS
SELECT i.codigo,
       i.descripcion,
       i.es_de_venta,
       i.es_de_compra,
       i.es_inventario,
       CASE WHEN i.es_por_lotes THEN 'LOTE'
            WHEN i.es_por_serie THEN 'SERIE'
            ELSE 'NINGUNA' END AS trazabilidad,
       i.metodo_contable,
       u.udm_id,
       u.name        AS grupo_udm,
       u.unidad_base
  FROM item i
  JOIN udm u ON u.udm_id = i.udm_id
 WHERE i.activo;

-- V2. Equivalencias de cada artículo (1 CAJA = 50 PZA, etc.)
CREATE OR REPLACE VIEW v_item_equivalencias AS
SELECT i.codigo,
       c.udm_codigo,
       c.factor_a_base,
       u.unidad_base,
       format('1 %s = %s %s', c.udm_codigo, trim_scale(c.factor_a_base), u.unidad_base) AS equivalencia
  FROM item i
  JOIN udm u              ON u.udm_id = i.udm_id
  JOIN udm_conversiones c ON c.udm_id = u.udm_id;

-- V3. Calidad de datos: artículos y grupos con problemas
CREATE OR REPLACE VIEW v_calidad_datos_item AS
SELECT 'ITEM'::text AS objeto, i.codigo AS referencia, 'ESTANDAR_SIN_COSTO_ESTANDAR'::text AS problema
  FROM item i
 WHERE i.activo AND i.metodo_contable = 'ESTANDAR' AND i.costo_estandar = 0
UNION ALL
SELECT 'UDM', u.name, 'GRUPO_SIN_CONVERSIONES'
  FROM udm u
  LEFT JOIN udm_conversiones c ON c.udm_id = u.udm_id
 GROUP BY u.udm_id, u.name
HAVING count(c.*) <= 1
UNION ALL
SELECT 'UDM', u.name, 'GRUPO_SIN_ARTICULOS'
  FROM udm u
  LEFT JOIN item i ON i.udm_id = u.udm_id
 WHERE i.codigo IS NULL;

COMMENT ON VIEW v_item_activos        IS 'Artículos activos con comportamiento, trazabilidad y UoM base.';
COMMENT ON VIEW v_item_equivalencias  IS 'Equivalencias de unidades por artículo.';
COMMENT ON VIEW v_calidad_datos_item  IS 'Hallazgos de calidad de datos del maestro de artículos y grupos de UoM.';
