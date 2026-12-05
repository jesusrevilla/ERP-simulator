// =====================================================================
// Grafo de la lista de materiales - ItemMaster Guardian (185348)
// Lo publica el agente con:  python -m itemmaster_guardian auditar   (requiere NEO4J_URI)
//
//   (:Item {sku, name, status, procurement, stock, reorder_point, early_warning})
//   (:Item)-[:HAS_COMPONENT {qty}]->(:Item)
// =====================================================================

CREATE CONSTRAINT guardian_item_185348 IF NOT EXISTS FOR (n:Item) REQUIRE n.sku IS UNIQUE;

// 1. Dónde se usa un artículo (dependencias directas e indirectas) - equivale al DFS where_used
//    :param sku => 'MB-B650'
MATCH p = (a:Item)-[:HAS_COMPONENT*1..]->(:Item {sku: $sku})
RETURN a.sku AS ensamble, a.status AS estado, length(p) AS nivel, [n IN nodes(p) | n.sku] AS camino
ORDER BY nivel, ensamble;

// 2. Impacto de obsoletar: ensambles vigentes que quedarían afectados
MATCH (a:Item)-[:HAS_COMPONENT*1..]->(c:Item {sku: $sku})
WHERE a.status IN ['Activo', 'En Desarrollo']
RETURN c.sku AS componente, collect(DISTINCT a.sku) AS ensambles_afectados;

// 3. Explosión de materiales con cantidad acumulada (producto -> componentes hoja)
//    :param sku => 'PC-GAMING-01'
MATCH p = (:Item {sku: $sku})-[:HAS_COMPONENT*1..]->(leaf:Item)
WHERE NOT (leaf)-[:HAS_COMPONENT]->()
RETURN leaf.sku AS componente,
       sum(reduce(q = 1.0, r IN relationships(p) | q * r.qty)) AS cantidad_por_unidad,
       leaf.stock AS stock
ORDER BY componente;

// 4. Dependencias circulares (debe regresar 0 filas)
MATCH p = (i:Item)-[:HAS_COMPONENT*1..]->(i)
RETURN [n IN nodes(p) | n.sku] AS ciclo;

// 5. Estructuras vigentes que usan componentes obsoletos o suspendidos
MATCH (a:Item)-[:HAS_COMPONENT*1..]->(c:Item)
WHERE a.status IN ['Activo', 'En Desarrollo'] AND c.status IN ['Obsoleto', 'Suspendido']
RETURN a.sku AS ensamble, a.status AS estado, collect(DISTINCT c.sku + ' (' + c.status + ')') AS componentes;

// 6. Componentes en alerta (stock <= alerta temprana) y qué productos frenarían
MATCH (c:Item)
WHERE c.status = 'Activo' AND c.early_warning > 0 AND c.stock <= c.early_warning
OPTIONAL MATCH (a:Item)-[:HAS_COMPONENT*1..]->(c)
RETURN c.sku AS componente, c.stock AS stock, c.reorder_point AS rop, c.early_warning AS alerta,
       collect(DISTINCT a.sku) AS productos_en_riesgo
ORDER BY c.stock;

// 7. Vista para Neo4j Browser
MATCH p = (:Item {sku: 'PC-GAMING-01'})-[:HAS_COMPONENT*1..]->()
RETURN p;
