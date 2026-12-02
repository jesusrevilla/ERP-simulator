// ============================================================================
// Consultas Cypher - Knowledge Graph de Envíos, POD, Zonas e Incidencias OTIF
// Matrícula: 177886 | Issues #394 y #395
// ============================================================================

// 1. Trazabilidad completa: Transportista -> Guía -> Zona / POD / Incidencia
MATCH (t:Transportista {proyecto: '177886'})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:DESTINO_ZONA]->(z:ZonaEntrega)
OPTIONAL MATCH (g)-[:CONFIRMADA_CON]->(pod:PruebaEntregaPOD)
OPTIONAL MATCH (g)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
RETURN
    t.codigo AS transportista_codigo,
    t.nombre AS transportista,
    g.folio_guia AS guia,
    g.cliente AS cliente,
    z.codigo_zona AS zona,
    g.estatus AS estatus,
    pod.bultos_recibidos AS bultos_recibidos,
    pod.es_otif AS es_otif,
    inc.folio_incidencia AS incidencia,
    inc.tipo_incidencia AS tipo_incidencia,
    inc.bultos_faltantes AS bultos_faltantes
ORDER BY g.folio_guia;

// 2. Ranking global OTIF de transportistas (con POD evaluado)
MATCH (t:Transportista {proyecto: '177886'})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:CONFIRMADA_CON]->(pod:PruebaEntregaPOD)
OPTIONAL MATCH (g)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
WITH
    t,
    count(DISTINCT pod) AS evaluadas,
    sum(CASE WHEN pod.es_otif THEN 1 ELSE 0 END) AS entregas_otif,
    count(DISTINCT inc) AS total_incidencias
RETURN
    t.codigo AS codigo,
    t.nombre AS transportista,
    t.tipo_servicio AS tipo_servicio,
    evaluadas,
    entregas_otif,
    total_incidencias,
    round((toFloat(entregas_otif) / evaluadas) * 10000) / 100.0 AS tasa_otif_pct
ORDER BY tasa_otif_pct DESC, total_incidencias ASC, evaluadas DESC;

// 3. Recomendación del transportista más confiable por zona (usada por el Agente IA)
// Parámetro esperado: $codigo_zona (ejemplo: 'ZONA-CTR' o 'ZONA-NTE')
MATCH (t:Transportista {proyecto: '177886'})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:DESTINO_ZONA]->(z:ZonaEntrega {codigo_zona: $codigo_zona})
MATCH (g)-[:CONFIRMADA_CON]->(pod:PruebaEntregaPOD)
OPTIONAL MATCH (g)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
WITH
    t,
    count(DISTINCT pod) AS evaluadas,
    sum(CASE WHEN pod.es_otif THEN 1 ELSE 0 END) AS entregas_otif,
    count(DISTINCT inc) AS total_incidencias
RETURN
    t.codigo AS codigo,
    t.nombre AS transportista,
    t.tipo_servicio AS tipo_servicio,
    evaluadas,
    entregas_otif,
    total_incidencias,
    round((toFloat(entregas_otif) / evaluadas) * 10000) / 100.0 AS tasa_otif_pct
ORDER BY tasa_otif_pct DESC, total_incidencias ASC, evaluadas DESC;

// 4. Análisis de incidencias por transportista y zona
MATCH (t:Transportista {proyecto: '177886'})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
MATCH (g)-[:DESTINO_ZONA]->(z:ZonaEntrega)
RETURN
    t.codigo AS transportista_codigo,
    t.nombre AS transportista,
    z.codigo_zona AS zona,
    g.folio_guia AS guia,
    g.cliente AS cliente,
    inc.folio_incidencia AS folio_incidencia,
    inc.tipo_incidencia AS tipo_incidencia,
    inc.bultos_faltantes AS bultos_faltantes
ORDER BY inc.bultos_faltantes DESC;
