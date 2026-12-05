// ============================================================================
// Proyecto Integrador ERP Inteligente - Módulo: Item Master (Knowledge Graph)
// Matrícula: 185105
// Archivo: item/185105/consultas_neo4j.cypher
// ============================================================================

// --- BLOQUE 1: Restricciones de unicidad en Neo4j ---
CREATE CONSTRAINT item_sku_unique IF NOT EXISTS
FOR (i:Item) REQUIRE i.sku IS UNIQUE;

CREATE CONSTRAINT category_code_unique IF NOT EXISTS
FOR (c:Category) REQUIRE c.code IS UNIQUE;

// --- BLOQUE 2: Carga de nodos y relaciones (sincronizado con PostgreSQL) ---
MERGE (c1:Category {code: 'CAT-ELEC', name: 'Electrónica'})
MERGE (c2:Category {code: 'CAT-MECA', name: 'Componentes Mecánicos'})
MERGE (c3:Category {code: 'CAT-EMPA', name: 'Material de Empaque'})

MERGE (i1:Item {sku: 'SKU-1001'})
  SET i1.name = 'Sensor Óptico Industrial V1', i1.status = 'DISCONTINUED', i1.standard_cost = 450.00
MERGE (i2:Item {sku: 'SKU-1002'})
  SET i2.name = 'Sensor Óptico Industrial V2', i2.status = 'ACTIVE', i2.standard_cost = 495.50
MERGE (i3:Item {sku: 'SKU-2001'})
  SET i3.name = 'Rodamiento Acero 6204', i3.status = 'ACTIVE', i3.standard_cost = 91.50
MERGE (i4:Item {sku: 'SKU-2002'})
  SET i4.name = 'Rodamiento Sellado 6204-2RS', i4.status = 'ACTIVE', i4.standard_cost = 92.00
MERGE (i5:Item {sku: 'SKU-3001'})
  SET i5.name = 'Caja Cartón Corrugado 40x40', i5.status = 'ACTIVE', i5.standard_cost = 0.00

MERGE (i1)-[:BELONGS_TO]->(c1)
MERGE (i2)-[:BELONGS_TO]->(c1)
MERGE (i3)-[:BELONGS_TO]->(c2)
MERGE (i4)-[:BELONGS_TO]->(c2)
MERGE (i5)-[:BELONGS_TO]->(c3)

// Relaciones de sustitución para agentes de compras e inventario
MERGE (i1)-[:SUBSTITUTE_OF {priority: 1, reason: 'Actualización de modelo'}]->(i2)
MERGE (i3)-[:SUBSTITUTE_OF {priority: 1, reason: 'Equivalente sellado'}]->(i4);

// --- CONSULTA CYPHER 1: Artículos activos por categoría ---
MATCH (i:Item {status: 'ACTIVE'})-[:BELONGS_TO]->(c:Category)
RETURN
    c.code AS codigo_categoria,
    c.name AS categoria,
    i.sku AS sku,
    i.name AS articulo,
    i.standard_cost AS costo_estandar
ORDER BY c.code, i.sku;

// --- CONSULTA CYPHER 2: Búsqueda de sustitutos activos para un artículo descontinuado ---
MATCH (origen:Item {sku: 'SKU-1001'})-[r:SUBSTITUTE_OF]->(sustituto:Item {status: 'ACTIVE'})
RETURN
    origen.sku AS sku_original,
    origen.status AS estado_original,
    sustituto.sku AS sku_sustituto,
    sustituto.name AS nombre_sustituto,
    sustituto.standard_cost AS costo_sustituto,
    r.priority AS prioridad,
    r.reason AS motivo
ORDER BY r.priority ASC;
