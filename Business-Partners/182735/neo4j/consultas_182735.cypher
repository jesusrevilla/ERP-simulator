// =====================================================================
// consultas_182735.cypher - Knowledge Graph de Business Partners
// Autor: Diego (INFERNUSRT23) - 182735
// Cargar antes con: python Business-Partners/182735/neo4j/bp_graph_182735.py
// Ejecutar en Neo4j Browser (http://localhost:7474) una consulta a la vez.
// =====================================================================

// C1. Vista general del grafo (para captura de pantalla)
MATCH (n) WHERE n.scope = '182735'
OPTIONAL MATCH (n)-[r]->(m) WHERE m.scope = '182735'
RETURN n, r, m;

// C2. Agente MRP: artículos cuyo proveedor preferente NO puede comprarse
//     y qué alternativos elegibles existen
MATCH (pref:DLPartner)-[s:SUPPLIES {preferred: true}]->(i:DLItem)
WHERE pref.can_buy = false
OPTIONAL MATCH (alt:DLPartner)-[a:SUPPLIES]->(i)
WHERE alt.can_buy = true
RETURN i.item_code AS articulo, pref.card_code AS preferente, pref.block_reason AS motivo,
       collect(alt.card_code + ' (LT ' + toString(a.lead_time_days) + 'd, MOQ ' + toString(a.moq) + ')') AS alternativos;

// C3. Agente Ventas: pedidos de cliente expuestos a un proveedor bloqueado
//     (cliente -> pedido -> artículo <- proveedor preferente bloqueado)
MATCH (c:DLPartner)-[:PLACED]->(o:DLCustomerOrder)-[:REQUESTS]->(i:DLItem)
      <-[:SUPPLIES {preferred: true}]-(s:DLPartner)
WHERE s.can_buy = false AND NOT o.status IN ['DELIVERED', 'CANCELLED']
RETURN c.name AS cliente, o.order_id AS pedido, o.window_end AS fin_ventana,
       i.item_code AS articulo, s.card_code AS proveedor_bloqueado;

// C4. Agente Planeación: artículos de fuente única (riesgo de abasto)
MATCH (i:DLItem)<-[:SUPPLIES]-(s:DLPartner)
WITH i, collect(s) AS proveedores
WITH i, proveedores, [p IN proveedores WHERE p.can_buy] AS elegibles
WHERE size(elegibles) <= 1
RETURN i.item_code AS articulo, size(proveedores) AS proveedores_total,
       [p IN elegibles | p.card_code] AS elegibles
ORDER BY size(elegibles), articulo;

// C5. Agente Calidad: proveedores con CoA rechazados y artículos afectados
MATCH (s:DLPartner)-[:ISSUED]->(c:DLCertificate {status: 'REJECTED'})-[:CERTIFIES]->(i:DLItem)
RETURN s.card_code AS proveedor, s.name AS nombre, i.item_code AS articulo,
       count(c) AS lotes_rechazados, collect(c.lot) AS lotes
ORDER BY lotes_rechazados DESC;

// C6. Trazabilidad (BP-CUST-03): de un pedido de cliente a sus proveedores
MATCH path = (c:DLPartner)-[:PLACED]->(o:DLCustomerOrder {order_id: 'SO-0001'})
             -[:REQUESTS]->(i:DLItem)<-[:SUPPLIES]-(s:DLPartner)
RETURN path;

// C7. Dependencia: cuántos clientes dependen indirectamente de cada proveedor
MATCH (s:DLPartner {type: 'V'})-[:SUPPLIES]->(i:DLItem)<-[:REQUESTS]-(o:DLCustomerOrder)<-[:PLACED]-(c:DLPartner)
RETURN s.card_code AS proveedor, s.can_buy AS elegible,
       count(DISTINCT c) AS clientes_dependientes, count(DISTINCT o) AS pedidos,
       collect(DISTINCT i.item_code) AS articulos
ORDER BY clientes_dependientes DESC, pedidos DESC;

// C8. Puntualidad por proveedor calculada en el grafo (compara con la vista SQL)
MATCH (s:DLPartner)-[:FULFILLS]->(po:DLPurchaseOrder {status: 'RECEIVED'})
RETURN s.card_code AS proveedor, count(po) AS recibidas,
       round(100.0 * sum(CASE WHEN po.on_time THEN 1 ELSE 0 END) / count(po), 1) AS pct_a_tiempo
ORDER BY pct_a_tiempo DESC;
