// =============================================================================
// Consultas Cypher - Modelo de Inventarios ERP (matrícula 182679)
// Modelo de grafo equivalente al relacional (Neo4j 5):
//   (:Item)-[:USA_GRUPO]->(:UomGroup)-[:BASE]->(:Uom)
//   (:UomGroup)-[:CONVIERTE {factor_a_base}]->(:Uom)
// NOTA: Neo4j no tiene DECIMAL; el grafo es para exploración/agentes. La conversión
// autoritativa y exacta es fn_convert_uom en PostgreSQL.
// =============================================================================

// --- Carga de ejemplo --------------------------------------------------------
CREATE CONSTRAINT item_codigo IF NOT EXISTS FOR (i:Item) REQUIRE i.codigo IS UNIQUE;
CREATE CONSTRAINT grupo_nombre IF NOT EXISTS FOR (g:UomGroup) REQUIRE g.name IS UNIQUE;

MERGE (g:UomGroup {name: 'Piezas y cajas'})
MERGE (pza:Uom {code: 'PZA', group: 'Piezas y cajas'})
MERGE (caja:Uom {code: 'CAJA', group: 'Piezas y cajas'})
MERGE (doc:Uom {code: 'DOCENA', group: 'Piezas y cajas'})
MERGE (g)-[:BASE]->(pza)
MERGE (g)-[:CONVIERTE {factor_a_base: 1.0}]->(pza)
MERGE (g)-[:CONVIERTE {factor_a_base: 50.0}]->(caja)
MERGE (g)-[:CONVIERTE {factor_a_base: 12.0}]->(doc)
MERGE (a1:Item {codigo: 'A1'})
  SET a1.descripcion = 'Tornillo hexagonal', a1.es_de_venta = true, a1.es_de_compra = true,
      a1.es_inventario = true, a1.es_por_lotes = true, a1.es_por_serie = false,
      a1.metodo_contable = 'PROMEDIO_MOVIL', a1.costo_estandar = 0.0, a1.activo = true
MERGE (a1)-[:USA_GRUPO]->(g);

// --- C1. Artículos activos por comportamiento --------------------------------
MATCH (i:Item {activo: true})
RETURN i.codigo, i.descripcion, i.es_de_venta, i.es_de_compra, i.es_inventario
ORDER BY i.codigo;

// --- C2. Artículos gestionados por lote o por serie --------------------------
MATCH (i:Item {activo: true})
WHERE i.es_por_lotes OR i.es_por_serie
RETURN i.codigo, CASE WHEN i.es_por_lotes THEN 'LOTE' ELSE 'SERIE' END AS trazabilidad;

// --- C3. Calidad de datos ----------------------------------------------------
MATCH (i:Item {metodo_contable: 'ESTANDAR', activo: true})
WHERE i.costo_estandar = 0
RETURN i.codigo, i.descripcion;

MATCH (g:UomGroup)
OPTIONAL MATCH (g)-[c:CONVIERTE]->(:Uom)
WITH g, count(c) AS unidades
WHERE unidades <= 1
RETURN g.name, unidades;

// --- C4. Tabla de equivalencias de un artículo (1 CAJA = 50 PZA) -------------
MATCH (:Item {codigo: 'A1'})-[:USA_GRUPO]->(g:UomGroup)-[:BASE]->(b:Uom),
      (g)-[c:CONVIERTE]->(u:Uom)
RETURN '1 ' + u.code + ' = ' + toString(c.factor_a_base) + ' ' + b.code AS equivalencia
ORDER BY c.factor_a_base DESC;

// --- C5. Conversión vía unidad base (2.5 CAJA -> PZA) ------------------------
MATCH (:Item {codigo: 'A1'})-[:USA_GRUPO]->(g:UomGroup),
      (g)-[f:CONVIERTE]->(:Uom {code: 'CAJA'}),
      (g)-[t:CONVIERTE]->(:Uom {code: 'PZA'})
RETURN 2.5 * f.factor_a_base / t.factor_a_base AS cantidad_convertida;  // 125.0

// --- C6. ¿Qué artículos comparten un grupo de unidades? ----------------------
MATCH (i:Item)-[:USA_GRUPO]->(g:UomGroup)
RETURN g.name, collect(i.codigo) AS articulos;
