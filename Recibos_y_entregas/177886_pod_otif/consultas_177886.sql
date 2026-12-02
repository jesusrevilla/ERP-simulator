-- ============================================================================
-- Consultas Analíticas SQL - Matrícula: 177886
-- ============================================================================

-- 1. Ranking OTIF por transportista (Vista analítica)
SELECT *
FROM vw_ranking_otif_transportistas_177886;

-- 2. Guías activas en tránsito clasificadas por riesgo de SLA
SELECT *
FROM vw_guias_riesgo_sla_177886;

-- 3. Incidencias abiertas con faltantes de bultos pendientes de reposición
SELECT
    inc.folio_incidencia,
    g.folio_guia,
    g.cliente,
    z.codigo_zona,
    t.codigo AS transportista_codigo,
    t.nombre AS transportista,
    inc.tipo_incidencia,
    inc.bultos_faltantes,
    inc.estatus,
    inc.fecha_registro
FROM incidencias_entrega_177886 inc
JOIN guias_embarque_177886 g ON g.guia_id = inc.guia_id
JOIN transportistas_177886 t ON t.transportista_id = inc.transportista_id
JOIN zonas_entrega_177886 z  ON z.zona_id = g.zona_id
WHERE inc.estatus = 'ABIERTA'
ORDER BY inc.bultos_faltantes DESC, inc.fecha_registro ASC;

-- 4. Desempeño OTIF desglosado por zona de entrega y transportista
SELECT
    z.codigo_zona,
    z.nombre AS zona,
    t.codigo AS transportista_codigo,
    t.nombre AS transportista,
    COUNT(pod.pod_id) AS entregas_evaluadas,
    COUNT(pod.pod_id) FILTER (WHERE pod.es_otif) AS entregas_otif,
    ROUND(
        (COUNT(pod.pod_id) FILTER (WHERE pod.es_otif)::NUMERIC / COUNT(pod.pod_id)::NUMERIC) * 100,
        2
    ) AS porcentaje_otif
FROM guias_embarque_177886 g
JOIN zonas_entrega_177886 z        ON z.zona_id = g.zona_id
JOIN transportistas_177886 t       ON t.transportista_id = g.transportista_id
JOIN pruebas_entrega_pod_177886 pod ON pod.guia_id = g.guia_id
GROUP BY z.codigo_zona, z.nombre, t.codigo, t.nombre
ORDER BY z.codigo_zona, porcentaje_otif DESC;

-- 5. Trazabilidad completa de entregas: Guía -> POD -> Incidencia
SELECT
    g.folio_guia,
    g.cliente,
    t.codigo AS transportista,
    z.codigo_zona,
    g.bultos_enviados,
    g.estatus,
    pod.receptor_nombre,
    pod.bultos_recibidos,
    pod.es_otif,
    inc.folio_incidencia,
    inc.tipo_incidencia,
    inc.bultos_faltantes
FROM guias_embarque_177886 g
JOIN transportistas_177886 t            ON t.transportista_id = g.transportista_id
JOIN zonas_entrega_177886 z             ON z.zona_id = g.zona_id
LEFT JOIN pruebas_entrega_pod_177886 pod ON pod.guia_id = g.guia_id
LEFT JOIN incidencias_entrega_177886 inc ON inc.guia_id = g.guia_id
ORDER BY g.guia_id;
