-- =====================================================================
--  ECO de Hojas de Ruta - vistas para los agentes - 184219
--  Requiere: 01_eco_schema.sql y 02_eco_funciones_triggers.sql
-- =====================================================================

BEGIN;

-- ECO que siguen en proceso, con su antiguedad y su efecto estimado
CREATE VIEW vw_eco_pendientes AS
SELECT s.eco_id,
       s.folio,
       h.numero                         AS hoja_ruta,
       h.version                        AS version_base,
       s.tipo_cambio,
       s.origen,
       s.prioridad,
       s.estatus,
       s.fecha_efectividad,
       (CURRENT_DATE - s.solicitado_en::DATE)  AS dias_abierto,
       (s.fecha_efectividad - CURRENT_DATE)    AS dias_para_efectividad,
       (SELECT count(*) FROM eco_detalle d WHERE d.eco_id = s.eco_id) AS cambios,
       fn_eco_delta_tiempo(s.eco_id)    AS delta_min_estimado,
       (SELECT count(*) FROM orden_produccion o
         WHERE o.hoja_ruta_id = s.hoja_ruta_id
           AND o.estatus IN ('PLANIFICADA', 'LIBERADA')) AS ordenes_abiertas
FROM eco_solicitud s
JOIN hoja_ruta h ON h.hoja_ruta_id = s.hoja_ruta_id
WHERE s.estatus IN ('ABIERTA', 'EN_REVISION', 'APROBADA');

-- Linaje de versiones: de que version y de que ECO viene cada una
CREATE VIEW vw_eco_linaje_versiones AS
SELECT h.numero,
       h.version,
       h.hoja_ruta_id,
       h.estatus,
       h.vigente_desde,
       h.vigente_hasta,
       h.tiempo_total_min,
       h.tiempo_total_min - lag(h.tiempo_total_min)
           OVER (PARTITION BY h.numero ORDER BY h.version) AS delta_vs_anterior_min,
       o.version   AS version_origen,
       s.folio     AS eco_folio,
       s.origen    AS eco_origen,
       s.motivo    AS eco_motivo
FROM hoja_ruta h
LEFT JOIN hoja_ruta o     ON o.hoja_ruta_id = h.hoja_origen_id
LEFT JOIN eco_solicitud s ON s.hoja_ruta_nueva_id = h.hoja_ruta_id;

-- Calidad de datos: versiones liberadas de la misma hoja con vigencias
-- traslapadas. Debe estar vacia; si no, RN-14 podria elegir dos versiones.
CREATE VIEW vw_eco_versiones_solapadas AS
SELECT a.numero,
       a.version AS version_a, a.vigente_desde AS desde_a, a.vigente_hasta AS hasta_a,
       b.version AS version_b, b.vigente_desde AS desde_b, b.vigente_hasta AS hasta_b
FROM hoja_ruta a
JOIN hoja_ruta b
  ON b.numero = a.numero
 AND b.version > a.version
WHERE a.liberado_en IS NOT NULL
  AND b.liberado_en IS NOT NULL
  AND a.vigente_desde <= COALESCE(b.vigente_hasta, 'infinity'::DATE)
  AND b.vigente_desde <= COALESCE(a.vigente_hasta, 'infinity'::DATE);

-- Calidad de datos: cambios a operaciones de una version 2 o posterior que
-- no quedaron ligados a ningun ECO (cambio de ingenieria sin documentar)
CREATE VIEW vw_eco_cambios_sin_eco AS
SELECT a.auditoria_id, a.fecha, a.tabla, a.operacion, h.numero, h.version, a.cambios
FROM eco_auditoria a
JOIN hoja_ruta h ON h.hoja_ruta_id = a.hoja_ruta_id
WHERE a.eco_id IS NULL
  AND a.tabla = 'hoja_ruta_operacion'
  AND h.version > 1;

-- Indicadores mensuales del proceso de cambios (vista materializada:
-- los agentes la leen seguido y solo cambia cuando se cierra un ECO).
CREATE MATERIALIZED VIEW mv_eco_indicadores AS
SELECT date_trunc('month', s.solicitado_en)::DATE                       AS mes,
       s.origen,
       count(*)                                                         AS eco_total,
       count(*) FILTER (WHERE s.estatus = 'IMPLEMENTADA')               AS implementados,
       count(*) FILTER (WHERE s.estatus = 'RECHAZADA')                  AS rechazados,
       count(*) FILTER (WHERE s.estatus IN ('ABIERTA', 'EN_REVISION', 'APROBADA')) AS en_proceso,
       round(100.0 * count(*) FILTER (WHERE s.estatus = 'RECHAZADA') / count(*), 1) AS pct_rechazo,
       round(avg(EXTRACT(EPOCH FROM (s.implementado_en - s.solicitado_en)) / 3600)
             FILTER (WHERE s.estatus = 'IMPLEMENTADA'), 1)              AS horas_promedio_implementacion,
       COALESCE(sum(fn_eco_delta_tiempo(s.eco_id))
             FILTER (WHERE s.estatus = 'IMPLEMENTADA'), 0)              AS delta_min_implementado
FROM eco_solicitud s
GROUP BY 1, 2;

-- Indice unico: permite REFRESH MATERIALIZED VIEW CONCURRENTLY
CREATE UNIQUE INDEX ux_mv_eco_indicadores ON mv_eco_indicadores (mes, origen);

COMMIT;
