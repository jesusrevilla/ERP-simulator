// 1. Buscar lotes disponibles de un material ordenados por fecha de caducidad (FEFO) excluyendo cuarentena
MATCH (m:Material {id: $material_id})
WHERE m.estado_calidad <> 'CUARENTENA' AND m.stock_actual > 0
RETURN m.id AS id, m.lote AS lote, m.fecha_caducidad AS caducidad, m.stock_actual AS disponible
ORDER BY m.fecha_caducidad ASC;

// 2. Auditar materiales en cuarentena asignados a una Orden de Producción
MATCH (op:OrdenProduccion {id: $op_id})-[:CONSUME]->(m:Material)
WHERE m.estado_calidad = 'CUARENTENA'
RETURN op.id AS orden, m.id AS material, m.lote AS lote, 'BLOQUEO_CALIDAD' AS alerta;

// 3. Registrar merma (scrap) y actualizar stock tras cierre de Orden de Producción
MATCH (op:OrdenProduccion {id: $op_id})-[:CONSUME]->(m:Material {lote: $lote})
SET m.stock_actual = m.stock_actual - ($cantidad_usada + $merma),
    op.porcentaje_merma = ($merma / $cantidad_usada) * 100
RETURN op.id AS orden, op.porcentaje_merma AS merma_calculada, m.stock_actual AS stock_restante;
