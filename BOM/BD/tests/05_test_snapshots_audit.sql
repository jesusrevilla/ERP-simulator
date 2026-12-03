-- ============================================================================
-- Pruebas Issue 5: Snapshots Inmutables y Auditoría JSONB (184149)
-- ============================================================================

INSERT INTO mrp_explosion_runs (parent_sku, cantidad_demanda, estado_ejecucion, costo_total_estimado, payload_evento)
VALUES (
    'PC001',
    1.0,
    'COMPLETADO',
    500.10,
    '{"evento": "BOM.Exploded", "parent_sku": "PC001", "materiales": [{"mp_sku": "GPU001", "cantidad": 1, "costo": 500.00}, {"mp_sku": "TORN-M3", "cantidad": 1, "costo": 0.10}]}'::jsonb
);

-- PRUEBA 1: Creación de Orden y Congelamiento de Snapshot con Hash SHA-256
DO $$
DECLARE
    v_run_id INT;
    v_res RECORD;
BEGIN
    SELECT MAX(run_id) INTO v_run_id FROM mrp_explosion_runs WHERE parent_sku = 'PC001';
    SELECT * INTO v_res FROM fn_crear_orden_con_snapshot(v_run_id, 'ORD-TEST-184149', 'moises_184149');

    ASSERT v_res.orden_id IS NOT NULL, 'FALLO PRUEBA 1: No se generó orden_id';
    ASSERT v_res.snapshot_id IS NOT NULL, 'FALLO PRUEBA 1: No se generó snapshot_id';
    ASSERT length(v_res.hash_sha256) = 64, 'FALLO PRUEBA 1: Hash SHA-256 inválido';
    RAISE NOTICE 'OK PRUEBA 1: Orden % y Snapshot % congelados (Hash: %)', v_res.orden_id, v_res.snapshot_id, v_res.hash_sha256;
END $$;

-- PRUEBA 2: Inmutabilidad ante UPDATE directo sobre orden_bom_snapshots
DO $$
DECLARE
    v_bloqueado BOOLEAN := FALSE;
BEGIN
    BEGIN
        UPDATE orden_bom_snapshots
        SET costo_total_congelado = 1.00
        WHERE parent_sku = 'PC001';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%BOM.SnapshotMutationRejected%' THEN
            v_bloqueado := TRUE;
        END IF;
    END;

    ASSERT v_bloqueado = TRUE, 'FALLO PRUEBA 2: El sistema permitió modificar un snapshot congelado';
    RAISE NOTICE 'OK PRUEBA 2: UPDATE bloqueado correctamente con BOM.SnapshotMutationRejected';
END $$;

-- PRUEBA 3: Inmutabilidad ante DELETE directo sobre orden_bom_snapshots
DO $$
DECLARE
    v_bloqueado BOOLEAN := FALSE;
BEGIN
    BEGIN
        DELETE FROM orden_bom_snapshots WHERE parent_sku = 'PC001';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%BOM.SnapshotMutationRejected%' THEN
            v_bloqueado := TRUE;
        END IF;
    END;

    ASSERT v_bloqueado = TRUE, 'FALLO PRUEBA 3: El sistema permitió eliminar un snapshot congelado';
    RAISE NOTICE 'OK PRUEBA 3: DELETE bloqueado correctamente con BOM.SnapshotMutationRejected';
END $$;

-- PRUEBA 4: Auditoría JSONB y cálculo de delta_cambios al actualizar una orden
DO $$
DECLARE
    v_delta JSONB;
BEGIN
    UPDATE ordenes_produccion
    SET estado = 'CERRADA'
    WHERE codigo_orden = 'ORD-TEST-184149';

    SELECT delta_cambios INTO v_delta
    FROM auditoria_bom
    WHERE tabla_afectada = 'ordenes_produccion'
      AND operacion = 'UPDATE'
    ORDER BY auditoria_id DESC
    LIMIT 1;

    ASSERT v_delta -> 'estado' ->> 'antes' = 'LIBERADA', 'FALLO PRUEBA 4: Valor anterior incorrecto en diff JSONB';
    ASSERT v_delta -> 'estado' ->> 'despues' = 'CERRADA', 'FALLO PRUEBA 4: Valor nuevo incorrecto en diff JSONB';
    RAISE NOTICE 'OK PRUEBA 4: Auditoría JSONB registrada con delta: %', v_delta;
END $$;

SELECT orden_id, codigo_orden, parent_sku, estado FROM ordenes_produccion WHERE codigo_orden = 'ORD-TEST-184149';
SELECT snapshot_id, orden_id, costo_total_congelado, hash_sha256 FROM orden_bom_snapshots WHERE parent_sku = 'PC001';
SELECT auditoria_id, tabla_afectada, operacion, delta_cambios, event_id FROM auditoria_bom ORDER BY auditoria_id DESC LIMIT 5;
