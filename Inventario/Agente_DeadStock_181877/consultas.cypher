// =====================================================================
// Consultas Cypher del Agente de Inventario Inmovilizado (Dead Stock)
// Matrícula: 181877
// =====================================================================


// ---------------------------------------------------------------------
// C1. Datos que usa el agente: por cada artículo y almacén con stock,
//     última salida, primera entrada, órdenes de compra abiertas y
//     almacenes donde el artículo sí tuvo demanda en los últimos 90 días.
//     (Es la misma consulta que ejecuta agente.py)
// ---------------------------------------------------------------------
MATCH (a:DS_Articulo)-[s:STOCK_EN]->(w:DS_Almacen)
WHERE s.cantidad > 0
OPTIONAL MATCH (sal:DS_Movimiento {tipo: 'SALIDA'})-[:AFECTA]->(a),
               (sal)-[:REGISTRADO_EN]->(w)
WITH a, w, s, max(sal.fecha) AS ultima_salida
OPTIONAL MATCH (ent:DS_Movimiento {tipo: 'ENTRADA'})-[:AFECTA]->(a),
               (ent)-[:REGISTRADO_EN]->(w)
WITH a, w, s, ultima_salida, min(ent.fecha) AS primera_entrada
OPTIONAL MATCH (oc:DS_OrdenCompra {estado: 'ABIERTA'})-[:INCLUYE]->(a)
WITH a, w, s, ultima_salida, primera_entrada, collect(DISTINCT oc.numero) AS ordenes_abiertas
OPTIONAL MATCH (dem:DS_Movimiento {tipo: 'SALIDA'})-[:AFECTA]->(a),
               (dem)-[:REGISTRADO_EN]->(otro:DS_Almacen)
WHERE otro <> w AND dem.fecha >= date() - duration({days: 90})
RETURN a.itemCode AS item_code, a.nombre AS nombre, a.costo AS costo,
       w.codigo AS almacen, s.cantidad AS stock,
       ultima_salida, primera_entrada, ordenes_abiertas,
       collect(DISTINCT otro.codigo) AS almacenes_con_demanda
ORDER BY item_code, almacen;


// ---------------------------------------------------------------------
// C2. Días sin movimiento y categoría de antigüedad (aging) por artículo
// ---------------------------------------------------------------------
MATCH (a:DS_Articulo)-[s:STOCK_EN]->(w:DS_Almacen)
OPTIONAL MATCH (m:DS_Movimiento)-[:AFECTA]->(a), (m)-[:REGISTRADO_EN]->(w)
WITH a, w, s,
     max(CASE WHEN m.tipo = 'SALIDA' THEN m.fecha END) AS ultima_salida,
     min(CASE WHEN m.tipo = 'ENTRADA' THEN m.fecha END) AS primera_entrada
WITH a, w, s,
     duration.inDays(coalesce(ultima_salida, primera_entrada), date()).days AS dias
RETURN a.itemCode AS articulo, w.codigo AS almacen, s.cantidad AS stock, dias,
       CASE
         WHEN dias <= 90  THEN 'ACTIVO'
         WHEN dias <= 180 THEN 'LENTO'
         WHEN dias <= 365 THEN 'INMOVILIZADO'
         ELSE 'OBSOLETO'
       END AS categoria
ORDER BY dias DESC;


// ---------------------------------------------------------------------
// C3. Capital inmovilizado total (más de 180 días sin movimiento)
// ---------------------------------------------------------------------
MATCH (a:DS_Articulo)-[s:STOCK_EN]->(w:DS_Almacen)
OPTIONAL MATCH (m:DS_Movimiento)-[:AFECTA]->(a), (m)-[:REGISTRADO_EN]->(w)
WITH a, w, s,
     coalesce(max(CASE WHEN m.tipo = 'SALIDA' THEN m.fecha END),
              min(CASE WHEN m.tipo = 'ENTRADA' THEN m.fecha END)) AS referencia
WITH a, w, s, duration.inDays(referencia, date()).days AS dias
WHERE dias > 180
RETURN count(*) AS registros_inmovilizados,
       sum(s.cantidad * a.costo) AS capital_inmovilizado;


// ---------------------------------------------------------------------
// C4. Órdenes de compra abiertas de artículos sin movimiento > 180 días
//     (candidatas a bloqueo / revisión)
// ---------------------------------------------------------------------
MATCH (oc:DS_OrdenCompra {estado: 'ABIERTA'})-[i:INCLUYE]->(a:DS_Articulo)
MATCH (a)-[s:STOCK_EN]->(w:DS_Almacen)
OPTIONAL MATCH (m:DS_Movimiento)-[:AFECTA]->(a), (m)-[:REGISTRADO_EN]->(w)
WITH oc, i, a, w, s,
     coalesce(max(CASE WHEN m.tipo = 'SALIDA' THEN m.fecha END),
              min(CASE WHEN m.tipo = 'ENTRADA' THEN m.fecha END)) AS referencia
WITH oc, i, a, w, s, duration.inDays(referencia, date()).days AS dias
WHERE dias > 180
RETURN oc.numero AS orden, a.itemCode AS articulo, i.cantidad AS cantidad_pedida,
       s.cantidad AS stock_actual, dias;


// ---------------------------------------------------------------------
// C5. Alertas generadas por el agente (después de ejecutar agente.py)
// ---------------------------------------------------------------------
MATCH (a:DS_Articulo)-[:GENERA_ALERTA]->(al:DS_Alerta)
RETURN a.itemCode AS articulo, al.almacen AS almacen, al.categoria AS categoria,
       al.accion AS accion, al.detalle AS detalle, al.fecha AS fecha
ORDER BY articulo, accion;


// ---------------------------------------------------------------------
// C6. Visualizar el grafo completo (para la captura de evidencia)
// ---------------------------------------------------------------------
MATCH (n)
WHERE n:DS_Articulo OR n:DS_Almacen OR n:DS_Movimiento
   OR n:DS_OrdenCompra OR n:DS_Alerta
OPTIONAL MATCH (n)-[r]-(m)
RETURN n, r, m;
