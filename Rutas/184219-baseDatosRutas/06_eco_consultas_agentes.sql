-- =====================================================================
--  ECO de Hojas de Ruta - consultas para los agentes - 184219
--  Requiere: Scheme.sql, 01, 02, 03 y 04
--  Cada consulta indica la decision del agente que soporta.
-- =====================================================================

\echo '--- C1. ECO pendientes por prioridad y efectividad'
-- Decision: que ECO revisar primero; escalar al Jefe de produccion los
-- que vencen en menos de 7 dias o afectan ordenes abiertas.
SELECT folio, hoja_ruta, version_base, origen, prioridad, estatus,
       fecha_efectividad, dias_para_efectividad, delta_min_estimado, ordenes_abiertas,
       CASE WHEN dias_para_efectividad < 7 OR ordenes_abiertas > 0
            THEN 'ESCALAR' ELSE 'EN TIEMPO' END AS decision
FROM vw_eco_pendientes
ORDER BY array_position(ARRAY['URGENTE', 'ALTA', 'MEDIA', 'BAJA']::VARCHAR[], prioridad),
         fecha_efectividad;

\echo '--- C2. Version de la hoja vigente a una fecha (RN-14)'
-- Decision: con que version crear una orden que inicia en esa fecha.
SELECT f.fecha, v.version, v.estatus, v.vigente_desde, v.vigente_hasta, v.tiempo_total_min
FROM (VALUES (DATE '2026-12-10'), (DATE '2026-12-20')) AS f (fecha)
LEFT JOIN LATERAL fn_eco_ruta_vigente('RUTA-GAMING-PC', f.fecha) v ON true;

\echo '--- C3. Diferencias entre la version 1 y la version 2'
-- Decision: aprobar o rechazar un cambio segun su efecto en tiempo y costo.
SELECT c.*
FROM hoja_ruta a, hoja_ruta b,
     LATERAL fn_eco_comparar_versiones(a.hoja_ruta_id, b.hoja_ruta_id) c
WHERE a.numero = 'RUTA-GAMING-PC' AND a.version = 1
  AND b.numero = 'RUTA-GAMING-PC' AND b.version = 2;

\echo '--- C4. Costo estandar y tiempo por version'
-- Decision: alertar si una version nueva sube el costo mas de 5 %.
SELECT h.version,
       h.tiempo_total_min,
       sum(fn_eco_costo_estandar(o.tiempo_preparacion_min, o.tiempo_ejecucion_min, c.costo_hora)) AS costo_estandar,
       round(100.0 * (sum(fn_eco_costo_estandar(o.tiempo_preparacion_min, o.tiempo_ejecucion_min, c.costo_hora))
             / lag(sum(fn_eco_costo_estandar(o.tiempo_preparacion_min, o.tiempo_ejecucion_min, c.costo_hora)))
               OVER (ORDER BY h.version) - 1), 1) AS variacion_pct
FROM hoja_ruta h
JOIN hoja_ruta_operacion o USING (hoja_ruta_id)
JOIN centro_trabajo c USING (centro_trabajo_id)
WHERE h.numero = 'RUTA-GAMING-PC'
GROUP BY h.version, h.tiempo_total_min
ORDER BY h.version;

\echo '--- C5. Ordenes abiertas afectadas por el ECO-2026-001 (F3)'
-- Decision: recrear las ordenes planificadas que inician despues de la
-- efectividad; las liberadas conservan su ruta.
SELECT i.*
FROM eco_solicitud s, LATERAL fn_eco_impacto_ordenes(s.eco_id) i
WHERE s.folio = 'ECO-2026-001';

\echo '--- C6. Evolucion de una etapa a traves de las versiones'
-- Decision: detectar etapas cuyo estandar cambia seguido (proceso inestable).
SELECT e.codigo AS etapa, h.version, o.secuencia, c.codigo AS centro,
       o.tiempo_preparacion_min + o.tiempo_ejecucion_min AS tiempo_min,
       s.folio AS eco_que_la_creo
FROM hoja_ruta_operacion o
JOIN hoja_ruta h      USING (hoja_ruta_id)
JOIN etapa_ruta e     USING (etapa_ruta_id)
JOIN centro_trabajo c USING (centro_trabajo_id)
LEFT JOIN eco_solicitud s ON s.hoja_ruta_nueva_id = h.hoja_ruta_id
WHERE h.numero = 'RUTA-GAMING-PC'
ORDER BY e.codigo, h.version;

\echo '--- C7. Etapas con mas solicitudes de cambio'
-- Decision: priorizar estudios de tiempos o mejoras de metodo.
SELECT e.codigo AS etapa,
       count(*)                                              AS solicitudes,
       count(*) FILTER (WHERE s.estatus = 'IMPLEMENTADA')    AS implementadas,
       string_agg(DISTINCT s.origen, ', ')                   AS origenes
FROM eco_detalle d
JOIN eco_solicitud s USING (eco_id)
JOIN etapa_ruta e    USING (etapa_ruta_id)
GROUP BY e.codigo
ORDER BY solicitudes DESC, e.codigo;

\echo '--- C8. Bitacora: historia del Total Run Time (usa el indice GIN)'
-- Decision: reconstruir quien cambio un estandar, cuando y con que ECO.
SELECT a.fecha::TIMESTAMP(0) AS fecha, h.numero, h.version, a.operacion,
       a.cambios -> 'tiempo_total_min' AS tiempo_total_antes_despues, s.folio AS eco
FROM eco_auditoria a
JOIN hoja_ruta h ON h.hoja_ruta_id = a.hoja_ruta_id
LEFT JOIN eco_solicitud s ON s.eco_id = a.eco_id
WHERE a.tabla = 'hoja_ruta'
  AND a.cambios ? 'tiempo_total_min'
ORDER BY a.auditoria_id;

\echo '--- C9. Calidad de datos: vigencias traslapadas y cambios sin ECO'
-- Decision: bloquear la planeacion si hay versiones traslapadas.
SELECT 'vigencias traslapadas' AS control, count(*) AS hallazgos FROM vw_eco_versiones_solapadas
UNION ALL
SELECT 'cambios sin ECO', count(*) FROM vw_eco_cambios_sin_eco;

\echo '--- C10. Indicadores del proceso de cambios'
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_eco_indicadores;
SELECT * FROM mv_eco_indicadores ORDER BY mes, origen;
