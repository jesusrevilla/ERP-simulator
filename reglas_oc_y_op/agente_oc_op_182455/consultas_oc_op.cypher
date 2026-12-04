// 1. Consultar Ordenes de Produccion y componentes requeridos/consumidos
MATCH (op:OrdenProduccion)-[:PRODUCE]->(pt:ProductoTerminado)
OPTIONAL MATCH (op)-[:CONSUME]->(m:Material)
RETURN op.id AS op_id,
       op.estado AS estado_op,
       pt.id AS producto_id,
       m.id AS material_id,
       m.stock_actual AS stock_actual
ORDER BY op.id;

// 2. Auditar Ordenes de Compra y su proveedor asociado
MATCH (oc:OrdenCompra)-[:SOLICITADA_A]->(prov:Proveedor)
RETURN oc.id AS oc_id,
       oc.estado AS estado_oc,
       oc.recibida AS recibida,
       prov.id AS proveedor_id,
       prov.activo AS proveedor_activo
ORDER BY oc.id;

// 3. Detectar materiales por debajo del punto de reorden
MATCH (m:Material)
WHERE (m.stock_fisico - m.stock_reservado + m.stock_en_transito) < m.punto_reorden
RETURN m.id AS material_id,
       m.stock_fisico AS stock_fisico,
       m.stock_reservado AS stock_reservado,
       m.stock_en_transito AS stock_en_transito,
       m.punto_reorden AS punto_reorden;