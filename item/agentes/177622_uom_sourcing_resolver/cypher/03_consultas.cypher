// =====================================================================
// Agente 5 - UoM & Sourcing Parameter Resolver | 177622
// 03. Consultas Cypher del agente (analisis y evidencias)
// Cada consulta termina en punto y coma y va precedida de un comentario // Qn.
// =====================================================================

// Q1. Grafo de equivalencias visibles para un articulo (globales + propias)
MATCH (a:Unit)-[c:CONVERTS_TO]->(b:Unit)
WHERE c.scope IN ['GLOBAL', 'RAM-DDR5-16'] AND c.authorized = true
RETURN a.code AS de, b.code AS a, c.factor AS factor, c.exact AS exacta, c.scope AS scope
ORDER BY scope, de;

// Q2. BFS en Cypher: ruta mas corta (en saltos) entre dos unidades para un articulo.
//     Se recorre sin direccion porque cada equivalencia es invertible.
MATCH (src:Unit {code: 'TARIMA'}), (dst:Unit {code: 'PZA'})
MATCH p = shortestPath((src)-[:CONVERTS_TO*..6]-(dst))
WHERE all(r IN relationships(p) WHERE r.scope IN ['GLOBAL', 'RAM-DDR5-16'] AND r.authorized = true)
RETURN [n IN nodes(p) | n.code] AS ruta, length(p) AS saltos,
       all(r IN relationships(p) WHERE r.exact) AS exacta;

// Q3. Comparacion de rutas G -> OZ: todas las rutas simples con saltos, exactitud y costo A*
//     (muestra por que A* prefiere G->KG->LB->OZ sobre el factor redondeado G->OZ)
MATCH p = (src:Unit {code: 'G'})-[:CONVERTS_TO*1..4]-(dst:Unit {code: 'OZ'})
WHERE all(r IN relationships(p) WHERE r.scope IN ['GLOBAL', 'PASTA-TERM'] AND r.authorized = true)
  AND all(i IN range(0, length(p) - 1) WHERE NOT nodes(p)[i] IN nodes(p)[i+1..])
RETURN [n IN nodes(p) | n.code] AS ruta, length(p) AS saltos,
       all(r IN relationships(p) WHERE r.exact) AS exacta,
       reduce(c = 0, r IN relationships(p) | c + 1 + CASE WHEN r.exact THEN 0 ELSE 5 END) AS costo_astar
ORDER BY costo_astar;

// Q4. Regla R1/R2: equivalencias entre dimensiones distintas que violan integridad
MATCH (a:Unit)-[c:CONVERTS_TO]->(b:Unit)
WHERE a.dimension <> b.dimension AND (c.scope = 'GLOBAL' OR c.authorized = false)
RETURN a.code AS de, a.dimension AS dim_origen, b.code AS a, b.dimension AS dim_destino,
       c.scope AS scope, c.authorized AS autorizada;

// Q5. Articulos que requieren reabasto (existencia <= punto de reorden)
MATCH (i:Item)-[:INVENTORY_UOM]->(u:Unit)
WHERE i.onHand <= i.reorderPoint
RETURN i.code AS articulo, i.name AS nombre, i.onHand AS existencia, i.reorderPoint AS punto_reorden,
       i.maxStock - i.onHand AS requerido, u.code AS unidad
ORDER BY i.critical DESC, articulo;

// Q6. Proveedor preferente bloqueado (alerta del agente)
MATCH (i:Item)-[s:SUPPLIED_BY {preferred: true}]->(v:Vendor)
WHERE v.status <> 'Activo'
RETURN i.code AS articulo, v.code AS proveedor, v.name AS nombre, v.status AS estatus;

// Q7. Dominio de cada articulo (MRV): proveedores activos y dentro del lead time maximo
MATCH (i:Item)
WHERE i.onHand <= i.reorderPoint
OPTIONAL MATCH (i)-[s:SUPPLIED_BY]->(v:Vendor)
WHERE v.status = 'Activo' AND (i.maxLeadTimeDays IS NULL OR s.leadTimeDays <= i.maxLeadTimeDays)
RETURN i.code AS articulo, count(v) AS tamano_dominio, collect(v.code) AS proveedores_validos
ORDER BY tamano_dominio ASC, articulo;

// Q8. Articulos sin ningun proveedor valido (candidatos a escalamiento)
MATCH (i:Item)
WHERE i.onHand <= i.reorderPoint
  AND NOT EXISTS {
    MATCH (i)-[s:SUPPLIED_BY]->(v:Vendor)
    WHERE v.status = 'Activo' AND (i.maxLeadTimeDays IS NULL OR s.leadTimeDays <= i.maxLeadTimeDays)
  }
RETURN i.code AS articulo, i.name AS nombre, i.critical AS critico;

// Q9. Ultimas decisiones escritas por el agente en el grafo
MATCH (d:AgentDecision)
OPTIONAL MATCH (d)-[:ABOUT_ITEM]->(i:Item)
OPTIONAL MATCH (d)-[:WITH_VENDOR]->(v:Vendor)
RETURN d.runId AS run, d.type AS tipo, d.severity AS severidad, i.code AS articulo, v.code AS proveedor, d.message AS mensaje
ORDER BY d.createdAt DESC, tipo
LIMIT 50;

// Q10. Recomendaciones de compra generadas por el agente
MATCH (r:PurchaseRecommendation)-[:FOR_ITEM]->(i:Item), (r)-[:FROM_VENDOR]->(v:Vendor)
RETURN r.runId AS run, i.code AS articulo, v.code AS proveedor, r.orderQty AS cantidad,
       r.purchaseUom AS unidad, r.overbuyPct AS sobrecompra_pct, r.status AS estado
ORDER BY r.createdAt DESC, articulo;
