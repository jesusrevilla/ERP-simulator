-- =====================================================================
--  ECO de Hojas de Ruta - pruebas automaticas - 184219
--  Requiere: Scheme.sql, 01, 02, 03 y 04 (datos de prueba)
--
--  Todo corre en una transaccion que se deshace al final (ROLLBACK), asi
--  el script se puede repetir. Cada prueba imprime "OK" o detiene la
--  ejecucion con "FALLO" (psql -v ON_ERROR_STOP=1 regresa codigo 3).
-- =====================================================================

BEGIN;

CREATE FUNCTION pg_temp.afirmar(p_prueba TEXT, p_condicion BOOLEAN, p_detalle TEXT)
RETURNS VOID AS $$
BEGIN
    IF p_condicion IS NOT TRUE THEN
        RAISE EXCEPTION 'FALLO %: %', p_prueba, p_detalle;
    END IF;
    RAISE NOTICE 'OK  % -> %', p_prueba, p_detalle;
END;
$$ LANGUAGE plpgsql;

-- p_patron se compara con el mensaje (LIKE) o con el SQLSTATE
CREATE FUNCTION pg_temp.esperar_error(p_prueba TEXT, p_sql TEXT, p_patron TEXT)
RETURNS VOID AS $$
DECLARE
    v_rechazado BOOLEAN := false;
    v_mensaje   TEXT;
    v_estado    TEXT;
BEGIN
    BEGIN
        EXECUTE p_sql;
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS v_mensaje = MESSAGE_TEXT, v_estado = RETURNED_SQLSTATE;
        v_rechazado := true;
    END;
    IF NOT v_rechazado THEN
        RAISE EXCEPTION 'FALLO %: la sentencia no fue rechazada', p_prueba;
    END IF;
    IF NOT (v_mensaje LIKE p_patron OR v_estado = p_patron) THEN
        RAISE EXCEPTION 'FALLO %: error inesperado [%] %', p_prueba, v_estado, v_mensaje;
    END IF;
    RAISE NOTICE 'OK  % -> rechazado [%] %', p_prueba, v_estado, v_mensaje;
END;
$$ LANGUAGE plpgsql;

-- Atajos
CREATE FUNCTION pg_temp.usuario(p_correo TEXT) RETURNS INTEGER AS $$
    SELECT usuario_id FROM usuario WHERE correo = p_correo;
$$ LANGUAGE sql;

CREATE FUNCTION pg_temp.hoja(p_version INTEGER) RETURNS INTEGER AS $$
    SELECT hoja_ruta_id FROM hoja_ruta WHERE numero = 'RUTA-GAMING-PC' AND version = p_version;
$$ LANGUAGE sql;

CREATE FUNCTION pg_temp.eco(p_folio TEXT) RETURNS INTEGER AS $$
    SELECT eco_id FROM eco_solicitud WHERE folio = p_folio;
$$ LANGUAGE sql;

-- ---------------------------------------------------------------------
-- T01-T03. RN-13: una version liberada no se edita
-- ---------------------------------------------------------------------
SELECT pg_temp.esperar_error('T01 RN-13 editar operacion liberada',
    format('UPDATE hoja_ruta_operacion SET tiempo_ejecucion_min = 70 WHERE hoja_ruta_id = %s AND secuencia = 1',
           pg_temp.hoja(1)),
    'RN-13:%');

SELECT pg_temp.esperar_error('T02 RN-13 borrar operacion liberada',
    format('DELETE FROM hoja_ruta_operacion WHERE hoja_ruta_id = %s AND secuencia = 3', pg_temp.hoja(2)),
    'RN-13:%');

SELECT pg_temp.esperar_error('T03 RN-13 agregar material a version liberada',
    format($q$INSERT INTO hoja_ruta_operacion_material (hoja_ruta_operacion_id, material_id, cantidad_base)
              SELECT o.hoja_ruta_operacion_id, m.material_id, 1
              FROM hoja_ruta_operacion o, material m
              WHERE o.hoja_ruta_id = %s AND o.secuencia = 4 AND m.codigo = 'SSD_1TB_NVMe'$q$,
           pg_temp.hoja(2)),
    'RN-13:%');

-- ---------------------------------------------------------------------
-- T04-T07. Alta del ECO
-- ---------------------------------------------------------------------
SELECT pg_temp.esperar_error('T04 ECO sobre version que ya no es la ultima',
    format($q$INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, motivo, fecha_efectividad, solicitado_por)
              VALUES ('ECO-T-00', %s, 'TIEMPO', 'Prueba', DATE '2027-03-01', %s)$q$,
           pg_temp.hoja(1), pg_temp.usuario('ana.procesos@techassembly.mx')),
    '%version posterior%');

SELECT pg_temp.esperar_error('T05 un solo ECO en proceso por version',
    format($q$INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, motivo, fecha_efectividad, solicitado_por)
              VALUES ('ECO-T-00', %s, 'TIEMPO', 'Prueba', DATE '2027-03-01', %s)$q$,
           pg_temp.hoja(2), pg_temp.usuario('ana.procesos@techassembly.mx')),
    '%ECO en proceso%');

-- ECO-2026-002 regresa a ABIERTA y se cancela para liberar la version 2
UPDATE eco_solicitud SET estatus = 'ABIERTA'   WHERE folio = 'ECO-2026-002';
UPDATE eco_solicitud SET estatus = 'CANCELADA' WHERE folio = 'ECO-2026-002';
SELECT pg_temp.afirmar('T06 cancelar ECO (EN_REVISION -> ABIERTA -> CANCELADA)',
    (SELECT estatus = 'CANCELADA' FROM eco_solicitud WHERE folio = 'ECO-2026-002'),
    'ECO-2026-002 cancelado');

SELECT pg_temp.esperar_error('T07 efectividad anterior a la vigencia de la base',
    format($q$INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, motivo, fecha_efectividad, solicitado_por)
              VALUES ('ECO-T-00', %s, 'TIEMPO', 'Prueba', DATE '2026-12-01', %s)$q$,
           pg_temp.hoja(2), pg_temp.usuario('ana.procesos@techassembly.mx')),
    '%debe ser posterior%');

SELECT pg_temp.esperar_error('T08 motivo vacio',
    format($q$INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, motivo, fecha_efectividad, solicitado_por)
              VALUES ('ECO-T-00', %s, 'TIEMPO', '   ', DATE '2027-03-01', %s)$q$,
           pg_temp.hoja(2), pg_temp.usuario('ana.procesos@techassembly.mx')),
    '23514');

-- ECO de prueba sobre la version 2
INSERT INTO etapa_ruta (codigo, descripcion) VALUES ('Etapa_X_Etiquetado', 'Etiquetado y serie');

INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, origen, motivo, fecha_efectividad, solicitado_por)
VALUES ('ECO-T-01', pg_temp.hoja(2), 'MIXTO', 'MANUAL',
        'Prueba: reordenar, quitar burn-in y agregar etiquetado', DATE '2027-02-01',
        pg_temp.usuario('ana.procesos@techassembly.mx'));

-- ---------------------------------------------------------------------
-- T09-T13. Transiciones y detalle
-- ---------------------------------------------------------------------
SELECT pg_temp.esperar_error('T09 transicion ABIERTA -> APROBADA',
    $q$UPDATE eco_solicitud SET estatus = 'APROBADA' WHERE folio = 'ECO-T-01'$q$,
    'Transicion no permitida%');

SELECT pg_temp.esperar_error('T10 enviar a revision sin detalle',
    $q$UPDATE eco_solicitud SET estatus = 'EN_REVISION' WHERE folio = 'ECO-T-01'$q$,
    '%no tiene detalle%');

SELECT pg_temp.esperar_error('T11 AGREGAR una etapa que ya existe',
    format($q$INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, secuencia_destino, centro_trabajo_id, tiempo_ejecucion_min)
              SELECT %s, 'AGREGAR', etapa_ruta_id, 1, (SELECT centro_trabajo_id FROM centro_trabajo WHERE codigo = 'CT-PRU'), 10
              FROM etapa_ruta WHERE codigo = 'Etapa_1_Base'$q$, pg_temp.eco('ECO-T-01')),
    '%ya existe en la version base%');

SELECT pg_temp.esperar_error('T12 MODIFICAR una etapa que no esta en la base',
    format($q$INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, tiempo_ejecucion_min)
              SELECT %s, 'MODIFICAR', etapa_ruta_id, 10
              FROM etapa_ruta WHERE codigo = 'Etapa_X_Etiquetado'$q$, pg_temp.eco('ECO-T-01')),
    '%no existe en la version base%');

UPDATE centro_trabajo SET activo = false WHERE codigo = 'CT-ENS2';
SELECT pg_temp.esperar_error('T13 centro de trabajo inactivo',
    format($q$INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, centro_trabajo_id)
              SELECT %s, 'MODIFICAR', etapa_ruta_id, (SELECT centro_trabajo_id FROM centro_trabajo WHERE codigo = 'CT-ENS2')
              FROM etapa_ruta WHERE codigo = 'Etapa_3_Graficos'$q$, pg_temp.eco('ECO-T-01')),
    '%inactivo%');
UPDATE centro_trabajo SET activo = true WHERE codigo = 'CT-ENS2';

-- Detalle valido (posiciones sobre la numeracion de la version 2):
-- la grafica sube a la posicion 2 (antes de la fuente), se quita el
-- burn-in y se agrega el etiquetado en la posicion 4
INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, secuencia_destino, centro_trabajo_id,
                         descripcion, tiempo_preparacion_min, tiempo_ejecucion_min)
SELECT pg_temp.eco('ECO-T-01'), d.accion, e.etapa_ruta_id, d.destino, c.centro_trabajo_id,
       d.descripcion, d.prep, d.ejec
FROM (VALUES
    ('MODIFICAR', 'Etapa_3_Graficos',   2,    NULL,     NULL,                  NULL::NUMERIC, NULL::NUMERIC),
    ('ELIMINAR',  'Etapa_4_Pruebas',    NULL, NULL,     NULL,                  NULL,          NULL),
    ('AGREGAR',   'Etapa_X_Etiquetado', 4,    'CT-PRU', 'Etiquetar y serie',   0,             10)
) AS d (accion, etapa, destino, centro, descripcion, prep, ejec)
JOIN etapa_ruta e ON e.codigo = d.etapa
LEFT JOIN centro_trabajo c ON c.codigo = d.centro;

SELECT pg_temp.afirmar('T14 delta estimado del ECO antes de implementarlo',
    fn_eco_delta_tiempo(pg_temp.eco('ECO-T-01')) = -20,
    format('delta = %s min (quita 30 de burn-in, agrega 10 de etiquetado)',
           fn_eco_delta_tiempo(pg_temp.eco('ECO-T-01'))));

UPDATE eco_solicitud SET estatus = 'EN_REVISION' WHERE folio = 'ECO-T-01';

SELECT pg_temp.esperar_error('T15 editar detalle fuera de ABIERTA',
    format('DELETE FROM eco_detalle WHERE eco_id = %s', pg_temp.eco('ECO-T-01')),
    '%solo se edita en estatus ABIERTA%');

SELECT pg_temp.esperar_error('T16 RN-12 quien solicita no aprueba',
    format($q$UPDATE eco_solicitud SET estatus = 'APROBADA', aprobado_por = %s WHERE folio = 'ECO-T-01'$q$,
           pg_temp.usuario('ana.procesos@techassembly.mx')),
    '23514');

SELECT pg_temp.esperar_error('T17 implementar un ECO no aprobado',
    format('SELECT fn_eco_implementar(%s, %s)', pg_temp.eco('ECO-T-01'),
           pg_temp.usuario('ana.procesos@techassembly.mx')),
    '%solo se implementa APROBADA%');

UPDATE eco_solicitud
   SET estatus = 'APROBADA', aprobado_por = pg_temp.usuario('luis.produccion@techassembly.mx')
 WHERE folio = 'ECO-T-01';

SELECT pg_temp.esperar_error('T18 marcar IMPLEMENTADA sin la funcion',
    $q$UPDATE eco_solicitud SET estatus = 'IMPLEMENTADA', hoja_ruta_nueva_id = 1,
                                implementado_en = now() WHERE folio = 'ECO-T-01'$q$,
    '%solo se implementa con fn_eco_implementar%');

-- ---------------------------------------------------------------------
-- T19-T24. Implementacion: version 3
-- ---------------------------------------------------------------------
SELECT fn_eco_implementar(pg_temp.eco('ECO-T-01'), pg_temp.usuario('ana.procesos@techassembly.mx'))
       AS version_3_id;

SELECT pg_temp.afirmar('T19 version 3 en BORRADOR con origen en la version 2',
    (SELECT estatus = 'BORRADOR' AND hoja_origen_id = pg_temp.hoja(2)
            AND vigente_desde = DATE '2027-02-01'
     FROM hoja_ruta WHERE hoja_ruta_id = pg_temp.hoja(3)),
    'v3 BORRADOR, origen v2, vigente desde 2027-02-01');

SELECT pg_temp.afirmar('T20 C1/D3 secuencia correlativa y nuevo orden',
    (SELECT string_agg(o.secuencia || ':' || e.codigo, ', ' ORDER BY o.secuencia)
     FROM hoja_ruta_operacion o JOIN etapa_ruta e USING (etapa_ruta_id)
     WHERE o.hoja_ruta_id = pg_temp.hoja(3))
    = '1:Etapa_1_Base, 2:Etapa_3_Graficos, 3:Etapa_2_Energia, 4:Etapa_X_Etiquetado',
    '1:Etapa_1_Base, 2:Etapa_3_Graficos, 3:Etapa_2_Energia, 4:Etapa_X_Etiquetado');

SELECT pg_temp.afirmar('T21 D2 Total Run Time recalculado',
    (SELECT tiempo_total_min FROM hoja_ruta WHERE hoja_ruta_id = pg_temp.hoja(3)) = 205,
    'v3 = 90 + 60 + 45 + 10 = 205 min');

SELECT pg_temp.afirmar('T22 materiales, recursos y asignacion copiados',
    (SELECT count(*) FROM hoja_ruta_operacion_material m
       JOIN hoja_ruta_operacion o USING (hoja_ruta_operacion_id)
      WHERE o.hoja_ruta_id = pg_temp.hoja(3)) = 6
    AND (SELECT count(*) FROM hoja_ruta_operacion_recurso r
       JOIN hoja_ruta_operacion o USING (hoja_ruta_operacion_id)
      WHERE o.hoja_ruta_id = pg_temp.hoja(3)) = 4
    AND (SELECT count(*) FROM hoja_ruta_asignacion WHERE hoja_ruta_id = pg_temp.hoja(3)) = 1,
    '6 materiales, 4 recursos y 1 asignacion');

SELECT pg_temp.afirmar('T23 ECO IMPLEMENTADO y registrado en el historial (RF-07)',
    (SELECT estatus = 'IMPLEMENTADA' AND hoja_ruta_nueva_id = pg_temp.hoja(3)
     FROM eco_solicitud WHERE folio = 'ECO-T-01')
    AND EXISTS (SELECT 1 FROM hoja_ruta_historial
                WHERE hoja_ruta_id = pg_temp.hoja(3) AND motivo LIKE '%ECO-T-01%'),
    'ECO-T-01 -> v3 y fila en hoja_ruta_historial');

SELECT pg_temp.afirmar('T24 auditoria ligada al ECO',
    (SELECT count(*) FROM eco_auditoria
     WHERE eco_id = pg_temp.eco('ECO-T-01') AND tabla = 'hoja_ruta_operacion' AND operacion = 'I') = 4
    AND current_setting('erp.eco_id', true) = '',
    '4 operaciones insertadas con eco_id y variable de sesion limpia');

-- ---------------------------------------------------------------------
-- T25. Comparacion de versiones
-- ---------------------------------------------------------------------
SELECT * FROM fn_eco_comparar_versiones(pg_temp.hoja(2), pg_temp.hoja(3));

SELECT pg_temp.afirmar('T25 comparar v2 contra v3',
    (SELECT string_agg(etapa || '=' || cambio, ', ' ORDER BY etapa)
     FROM fn_eco_comparar_versiones(pg_temp.hoja(2), pg_temp.hoja(3)))
    = 'Etapa_1_Base=SIN_CAMBIO, Etapa_2_Energia=REORDENADA, Etapa_3_Graficos=REORDENADA, '
      'Etapa_4_Pruebas=ELIMINADA, Etapa_X_Etiquetado=AGREGADA'
    AND (SELECT sum(delta_min) FROM fn_eco_comparar_versiones(pg_temp.hoja(2), pg_temp.hoja(3))) = -20,
    '2 reordenadas, 1 eliminada, 1 agregada; delta total -20 min');

-- ---------------------------------------------------------------------
-- T26-T27. Cambios en BORRADOR fuera de un ECO quedan auditados
-- ---------------------------------------------------------------------
UPDATE hoja_ruta_operacion SET tiempo_ejecucion_min = 12
 WHERE hoja_ruta_id = pg_temp.hoja(3) AND secuencia = 4;

SELECT pg_temp.afirmar('T26 auditoria guarda solo las columnas que cambiaron',
    (SELECT cambios = '{"tiempo_ejecucion_min": [10.00, 12.00]}'::JSONB
     FROM eco_auditoria
     WHERE tabla = 'hoja_ruta_operacion' AND operacion = 'U' AND hoja_ruta_id = pg_temp.hoja(3)
     ORDER BY auditoria_id DESC LIMIT 1),
    'cambios = {"tiempo_ejecucion_min": [10.00, 12.00]}');

SELECT pg_temp.afirmar('T27 vista de cambios sin ECO',
    (SELECT count(*) FROM vw_eco_cambios_sin_eco WHERE version = 3) = 1,
    '1 cambio de v3 sin ECO detectado');

-- ---------------------------------------------------------------------
-- T28-T31. Liberacion, vigencias y consulta a una fecha
-- ---------------------------------------------------------------------
UPDATE hoja_ruta SET estatus = 'EN_REVISION' WHERE hoja_ruta_id = pg_temp.hoja(3);
UPDATE hoja_ruta
   SET estatus = 'LIBERADA', aprobado_por = pg_temp.usuario('luis.produccion@techassembly.mx'),
       liberado_en = now()
 WHERE hoja_ruta_id = pg_temp.hoja(3);

SELECT pg_temp.afirmar('T28 al liberar v3 se cierra la vigencia de v2',
    (SELECT vigente_hasta = DATE '2027-01-31' FROM hoja_ruta WHERE hoja_ruta_id = pg_temp.hoja(2))
    AND NOT EXISTS (SELECT 1 FROM vw_eco_versiones_solapadas),
    'v2 vigente hasta 2027-01-31 y sin traslapes');

SELECT pg_temp.afirmar('T29 version vigente a una fecha',
    (SELECT version FROM fn_eco_ruta_vigente('RUTA-GAMING-PC', DATE '2026-12-01')) = 1
    AND (SELECT version FROM fn_eco_ruta_vigente('RUTA-GAMING-PC', DATE '2026-12-20')) = 2
    AND (SELECT version FROM fn_eco_ruta_vigente('RUTA-GAMING-PC', DATE '2027-02-01')) = 3
    AND NOT EXISTS (SELECT 1 FROM fn_eco_ruta_vigente('RUTA-GAMING-PC', DATE '2026-10-01')),
    '2026-12-01 -> v1, 2026-12-20 -> v2, 2027-02-01 -> v3, 2026-10-01 -> ninguna');

SELECT pg_temp.esperar_error('T30 RN-14 una orden nueva no puede usar una version vencida',
    format($q$INSERT INTO orden_produccion (folio, material_id, cantidad, almacen_id, hoja_ruta_id,
                                           fecha_inicio, fecha_fin, creado_por)
              SELECT 'OP-T-01', m.material_id, 1, a.almacen_id, %s, DATE '2026-12-20', DATE '2026-12-21', %s
              FROM material m, almacen a WHERE m.codigo = 'Gaming_PC' AND a.codigo = 'ALM-01'$q$,
           pg_temp.hoja(1), pg_temp.usuario('pedro.planeacion@techassembly.mx')),
    'RN-14:%');

-- Version manual con vigencia que choca con v2 y v3
INSERT INTO hoja_ruta (numero, version, descripcion, vigente_desde, creado_por)
VALUES ('RUTA-GAMING-PC', 10, 'Version fuera de proceso', DATE '2026-11-15',
        pg_temp.usuario('ana.procesos@techassembly.mx'));
INSERT INTO hoja_ruta_operacion (hoja_ruta_id, secuencia, etapa_ruta_id, centro_trabajo_id, tiempo_ejecucion_min)
SELECT pg_temp.hoja(10), 1, e.etapa_ruta_id, c.centro_trabajo_id, 30
FROM etapa_ruta e, centro_trabajo c WHERE e.codigo = 'Etapa_1_Base' AND c.codigo = 'CT-ENS';
UPDATE hoja_ruta SET estatus = 'EN_REVISION' WHERE hoja_ruta_id = pg_temp.hoja(10);

SELECT pg_temp.esperar_error('T31 liberar una version con vigencia traslapada',
    format($q$UPDATE hoja_ruta SET estatus = 'LIBERADA', aprobado_por = %s, liberado_en = now()
              WHERE hoja_ruta_id = %s$q$,
           pg_temp.usuario('luis.produccion@techassembly.mx'), pg_temp.hoja(10)),
    '%se traslapa%');

-- ---------------------------------------------------------------------
-- T32. Impacto del ECO-2026-001 en las ordenes abiertas (F3)
-- ---------------------------------------------------------------------
SELECT * FROM fn_eco_impacto_ordenes(pg_temp.eco('ECO-2026-001'));

SELECT pg_temp.afirmar('T32 impacto en ordenes abiertas',
    (SELECT string_agg(folio || '=' || split_part(accion_sugerida, ':', 1), ', ' ORDER BY folio)
     FROM fn_eco_impacto_ordenes(pg_temp.eco('ECO-2026-001')))
    = 'OP-001=CONSERVAR, OP-002=RECREAR, OP-003=CONSERVAR'
    AND (SELECT DISTINCT delta_min_ruta FROM fn_eco_impacto_ordenes(pg_temp.eco('ECO-2026-001'))) = 15,
    'OP-001 liberada conserva, OP-002 se recrea, OP-003 conserva; +15 min');

-- ---------------------------------------------------------------------
-- T33. Indicadores (vista materializada)
-- ---------------------------------------------------------------------
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_eco_indicadores;

SELECT * FROM mv_eco_indicadores ORDER BY mes, origen;

SELECT pg_temp.afirmar('T33 indicadores consistentes con eco_solicitud',
    (SELECT sum(eco_total) FROM mv_eco_indicadores) = (SELECT count(*) FROM eco_solicitud)
    AND (SELECT sum(implementados) FROM mv_eco_indicadores) = 2
    AND (SELECT sum(rechazados) FROM mv_eco_indicadores) = 1,
    '4 ECO: 2 implementados, 1 rechazado, 1 cancelado');

\echo '=========================================='
\echo ' 33 pruebas OK - se deshacen los cambios'
\echo '=========================================='

ROLLBACK;
