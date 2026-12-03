-- ============================================================================
-- Issue 5: Trazabilidad de Órdenes, Snapshots Inmutables y Auditoría JSONB
-- Matrícula: 184149
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Compatibilidad con Issue 4 (por si aún no se fusiona en development)
CREATE TABLE IF NOT EXISTS mrp_explosion_runs (
    run_id SERIAL PRIMARY KEY,
    parent_sku VARCHAR(50) NOT NULL,
    cantidad_demanda NUMERIC(14, 4) NOT NULL,
    fecha_demanda TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    estado_ejecucion VARCHAR(30) NOT NULL DEFAULT 'COMPLETADO',
    costo_total_estimado NUMERIC(14, 2) NOT NULL DEFAULT 0,
    payload_evento JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- 2. Tabla de Órdenes de Producción
CREATE TABLE IF NOT EXISTS ordenes_produccion (
    orden_id SERIAL PRIMARY KEY,
    codigo_orden VARCHAR(50) UNIQUE NOT NULL,
    run_id INT NOT NULL REFERENCES mrp_explosion_runs(run_id),
    parent_sku VARCHAR(50) NOT NULL,
    cantidad_planificada NUMERIC(14, 4) NOT NULL CHECK (cantidad_planificada > 0),
    estado VARCHAR(30) NOT NULL DEFAULT 'LIBERADA'
        CHECK (estado IN ('PLANIFICADA', 'LIBERADA', 'EN_PROCESO', 'CERRADA', 'CANCELADA')),
    creado_por VARCHAR(100) NOT NULL DEFAULT current_user,
    fecha_creacion TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    fecha_actualizacion TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Bóveda de Snapshots Inmutables de BOM (BOM.SnapshotFrozen)
CREATE TABLE IF NOT EXISTS orden_bom_snapshots (
    snapshot_id SERIAL PRIMARY KEY,
    orden_id INT NOT NULL UNIQUE REFERENCES ordenes_produccion(orden_id),
    run_id INT NOT NULL REFERENCES mrp_explosion_runs(run_id),
    parent_sku VARCHAR(50) NOT NULL,
    costo_total_congelado NUMERIC(14, 2) NOT NULL,
    snapshot_payload JSONB NOT NULL,
    hash_sha256 VARCHAR(64) NOT NULL,
    fecha_congelamiento TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Auditoría JSONB (compatible con schema.sql e Issue 4)
CREATE TABLE IF NOT EXISTS auditoria_bom (
    auditoria_id SERIAL PRIMARY KEY,
    fecha_auditoria TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE auditoria_bom
    ADD COLUMN IF NOT EXISTS tabla_afectada VARCHAR(100),
    ADD COLUMN IF NOT EXISTS operacion VARCHAR(20),
    ADD COLUMN IF NOT EXISTS registro_id VARCHAR(100),
    ADD COLUMN IF NOT EXISTS datos_anteriores JSONB,
    ADD COLUMN IF NOT EXISTS datos_nuevos JSONB,
    ADD COLUMN IF NOT EXISTS delta_cambios JSONB,
    ADD COLUMN IF NOT EXISTS event_id VARCHAR(50),
    ADD COLUMN IF NOT EXISTS usuario VARCHAR(100) DEFAULT current_user,
    ADD COLUMN IF NOT EXISTS fecha_auditoria TIMESTAMPTZ DEFAULT NOW();

-- Índices GIN para consultas rápidas en JSONB y B-Tree para trazabilidad
CREATE INDEX IF NOT EXISTS idx_snapshots_payload_gin
    ON orden_bom_snapshots USING GIN (snapshot_payload);

CREATE INDEX IF NOT EXISTS idx_auditoria_delta_gin
    ON auditoria_bom USING GIN (delta_cambios);

CREATE INDEX IF NOT EXISTS idx_ordenes_parent_sku
    ON ordenes_produccion (parent_sku, fecha_creacion DESC);

-- 5. Función: Crear Orden y Congelar Snapshot desde Corrida MRP
CREATE OR REPLACE FUNCTION fn_crear_orden_con_snapshot(
    p_run_id INT,
    p_codigo_orden VARCHAR,
    p_usuario VARCHAR DEFAULT current_user
) RETURNS TABLE (
    orden_id INT,
    snapshot_id INT,
    hash_sha256 VARCHAR,
    evento_emitido VARCHAR
) AS $$
DECLARE
    v_run RECORD;
    v_orden_id INT;
    v_snapshot_id INT;
    v_hash VARCHAR(64);
BEGIN
    SELECT * INTO v_run
    FROM mrp_explosion_runs
    WHERE mrp_explosion_runs.run_id = p_run_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'BOM.ValidationFailed: La corrida MRP % no existe.', p_run_id;
    END IF;

    IF v_run.estado_ejecucion NOT IN ('COMPLETADO', 'EXITOSO', 'SUCCESS') THEN
        RAISE EXCEPTION 'BOM.ValidationFailed: La corrida MRP % tiene estado inválido (%).',
            p_run_id, v_run.estado_ejecucion;
    END IF;

    INSERT INTO ordenes_produccion (
        codigo_orden, run_id, parent_sku, cantidad_planificada, estado, creado_por
    ) VALUES (
        p_codigo_orden, p_run_id, v_run.parent_sku, v_run.cantidad_demanda, 'LIBERADA', p_usuario
    )
    RETURNING ordenes_produccion.orden_id INTO v_orden_id;

    v_hash := encode(digest(v_run.payload_evento::text, 'sha256'), 'hex');

    INSERT INTO orden_bom_snapshots (
        orden_id, run_id, parent_sku, costo_total_congelado, snapshot_payload, hash_sha256
    ) VALUES (
        v_orden_id, p_run_id, v_run.parent_sku, v_run.costo_total_estimado, v_run.payload_evento, v_hash
    )
    RETURNING orden_bom_snapshots.snapshot_id INTO v_snapshot_id;

    RETURN QUERY SELECT v_orden_id, v_snapshot_id, v_hash, 'BOM.SnapshotFrozen'::VARCHAR;
END;
$$ LANGUAGE plpgsql;

-- 6. Trigger de Inmutabilidad: Prohíbe UPDATE y DELETE en snapshots
CREATE OR REPLACE FUNCTION fn_proteger_inmutabilidad_snapshot()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'BOM.SnapshotMutationRejected: El snapshot % de la orden % es inmutable (operación % prohibida).',
        OLD.snapshot_id, OLD.orden_id, TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_bloquear_mutacion_snapshot ON orden_bom_snapshots;
CREATE TRIGGER trg_bloquear_mutacion_snapshot
    BEFORE UPDATE OR DELETE ON orden_bom_snapshots
    FOR EACH ROW
    EXECUTE FUNCTION fn_proteger_inmutabilidad_snapshot();

-- 7. Trigger de Auditoría JSONB: Calcula Diff automático (OLD vs NEW)
CREATE OR REPLACE FUNCTION fn_trg_auditar_cambios_jsonb()
RETURNS TRIGGER AS $$
DECLARE
    v_old JSONB;
    v_new JSONB;
    v_diff JSONB := '{}'::jsonb;
    v_key TEXT;
    v_reg_id TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_new := to_jsonb(NEW);
        v_reg_id := COALESCE(v_new->>'orden_id', v_new->>'snapshot_id', 'N/A');
    ELSIF TG_OP = 'UPDATE' THEN
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);
        v_reg_id := COALESCE(v_new->>'orden_id', v_new->>'snapshot_id', 'N/A');
        FOR v_key IN SELECT jsonb_object_keys(v_new) LOOP
            IF (v_old -> v_key) IS DISTINCT FROM (v_new -> v_key) THEN
                v_diff := v_diff || jsonb_build_object(
                    v_key, jsonb_build_object('antes', v_old -> v_key, 'despues', v_new -> v_key)
                );
            END IF;
        END LOOP;
    ELSIF TG_OP = 'DELETE' THEN
        v_old := to_jsonb(OLD);
        v_reg_id := COALESCE(v_old->>'orden_id', v_old->>'snapshot_id', 'N/A');
    END IF;

    INSERT INTO auditoria_bom (
        tabla_afectada, operacion, registro_id, datos_anteriores, datos_nuevos, delta_cambios, event_id, usuario
    ) VALUES (
        TG_TABLE_NAME, TG_OP, v_reg_id, v_old, v_new, v_diff, 'BOM.AuditLogged', current_user
    );

    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_auditar_ordenes_produccion ON ordenes_produccion;
CREATE TRIGGER trg_auditar_ordenes_produccion
    AFTER INSERT OR UPDATE OR DELETE ON ordenes_produccion
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_auditar_cambios_jsonb();

DROP TRIGGER IF EXISTS trg_auditar_insert_snapshot ON orden_bom_snapshots;
CREATE TRIGGER trg_auditar_insert_snapshot
    AFTER INSERT ON orden_bom_snapshots
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_auditar_cambios_jsonb();
