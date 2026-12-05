// ============================================================================
// PROYECTO INTEGRADOR ERP INTELIGENTE - MÓDULO BILL OF MATERIALS (BOM)
// COMPONENTE: Issue 3 - Knowledge Graph del BOM en Neo4j
// MATRÍCULA: 185019
// RAMA: feature/185019
// ISSUE: #295
// ARCHIVO: BOM/BD/bom_knowledge_graph.cypher
// ============================================================================

// 1. RESTRICCIONES DE UNICIDAD E ÍNDICES
CREATE CONSTRAINT art_sku_unique IF NOT EXISTS
FOR (a:Articulo) REQUIRE a.sku IS UNIQUE;

CREATE CONSTRAINT ver_bom_id_unique IF NOT EXISTS
FOR (v:VersionBOM) REQUIRE v.bom_id IS UNIQUE;

CREATE INDEX art_tipo_item_idx IF NOT EXISTS
FOR (a:Articulo) ON (a.tipo_item);

CREATE INDEX ver_bom_estado_idx IF NOT EXISTS
FOR (v:VersionBOM) ON (v.estado);


// 2. CARGA / SINCRONIZACIÓN DE ARTÍCULOS Y VERSIONES BOM (PARÁMETROS $articulos, $boms, $lineas)
// Nodos de artículos con etiqueta específica de rol además de :Articulo
UNWIND $articulos AS row
MERGE (a:Articulo {sku: row.sku})
SET a.descripcion = row.descripcion,
    a.tipo_item = row.tipo_item,
    a.uom_base_id = row.uom_base_id,
    a.es_discreto = row.es_discreto,
    a.costo_estandar = toFloat(row.costo_estandar),
    a.activo = row.activo,
    a.updated_at = datetime()
FOREACH (_ IN CASE WHEN row.tipo_item = 'PT' THEN [1] ELSE [] END | SET a:ProductoTerminado)
FOREACH (_ IN CASE WHEN row.tipo_item = 'SE' THEN [1] ELSE [] END | SET a:Subensamble)
FOREACH (_ IN CASE WHEN row.tipo_item = 'MP' THEN [1] ELSE [] END | SET a:MateriaPrima);

// Nodos :VersionBOM y relación (:Articulo)-[:TIENE_VERSION]->(:VersionBOM)
UNWIND $boms AS bom
MATCH (p:Articulo {sku: bom.parent_sku})
MERGE (v:VersionBOM {bom_id: bom.bom_id})
SET v.version_codigo = bom.version_codigo,
    v.estado = bom.estado,
    v.cantidad_base = toFloat(bom.cantidad_base),
    v.uom_id = bom.uom_id,
    v.fecha_inicio = CASE WHEN bom.fecha_inicio IS NOT NULL THEN datetime(bom.fecha_inicio) ELSE NULL END,
    v.fecha_fin = CASE WHEN bom.fecha_fin IS NOT NULL THEN datetime(bom.fecha_fin) ELSE NULL END
MERGE (p)-[tv:TIENE_VERSION]->(v)
SET tv.estado = bom.estado,
    tv.version_codigo = bom.version_codigo;

// Relaciones dirigidas (:Articulo)-[:ENSAMBLA_CON {cantidad, scrap_merma, uom, version, bom_id}]->(:Articulo)
UNWIND $lineas AS lin
MATCH (padre:Articulo {sku: lin.parent_sku})
MATCH (comp:Articulo {sku: lin.component_sku})
MERGE (padre)-[rel:ENSAMBLA_CON {bom_id: lin.bom_id, componente_sku: lin.component_sku}]->(comp)
SET rel.cantidad = toFloat(lin.cantidad),
    rel.scrap_merma = toFloat(lin.scrap_merma),
    rel.uom = lin.uom_id,
    rel.version = lin.version_codigo,
    rel.estado_bom = lin.estado;


// 3. CONSULTA DE AUDITORÍA: DETECCIÓN DE CICLOS EN EL GRAFO (RN-13)
// Si el grafo es un DAG válido, esta consulta debe devolver 0 registros.
MATCH p = (a:Articulo)-[:ENSAMBLA_CON*1..20]->(a)
RETURN [n IN nodes(p) | n.sku] AS ruta_ciclo,
       length(p) AS longitud_ciclo;


// 4. CONSULTA DE EXPLOSIÓN E IMPACTO (CONSUMO ACUMULADO CON MERMA)
// Recorre rutas desde un producto/subensamble ($sku_raiz) hacia sus componentes
// acumulando la cantidad bruta por paso: cantidad * (1 / (1 - scrap_merma)).
MATCH path = (raiz:Articulo {sku: $sku_raiz})-[rels:ENSAMBLA_CON*1..15]->(comp:Articulo)
WHERE ALL(r IN rels WHERE r.estado_bom = 'ACTIVO')
WITH raiz, comp, path, rels,
     reduce(
         factor = toFloat($cantidad_objetivo),
         r IN rels |
         factor * (toFloat(r.cantidad) / (1.0 - toFloat(r.scrap_merma)))
     ) AS cantidad_bruta_acumulada
RETURN raiz.sku AS producto_raiz,
       comp.sku AS componente_sku,
       comp.descripcion AS descripcion_componente,
       comp.tipo_item AS tipo_item,
       [n IN nodes(path) | n.sku] AS ruta_jerarquica,
       length(path) AS nivel,
       round(cantidad_bruta_acumulada * 10000.0) / 10000.0 AS cantidad_bruta_estimada
ORDER BY nivel ASC, comp.sku ASC;


// 5. CONSULTA WHERE-USED (IMPLOSIÓN ASCENDENTE POR DESABASTO - RF03 / RN-12)
// Dado un componente con desabasto ($sku_faltante), identifica qué subensambles
// y productos terminados dependen directa o indirectamente de él.
MATCH path = (comp:Articulo {sku: $sku_faltante})<-[rels:ENSAMBLA_CON*1..15]-(superior:Articulo)
RETURN comp.sku AS componente_afectado,
       superior.sku AS sku_superior,
       superior.descripcion AS descripcion_superior,
       superior.tipo_item AS tipo_superior,
       [n IN reverse(nodes(path)) | n.sku] AS ruta_de_impacto,
       length(path) AS niveles_de_distancia,
       [r IN reverse(rels) | {bom_id: r.bom_id, version: r.version, estado: r.estado_bom}] AS versiones_involucradas
ORDER BY niveles_de_distancia ASC, superior.sku ASC;
