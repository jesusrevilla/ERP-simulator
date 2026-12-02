-- ============================================================================
-- PRUEBAS UNITARIAS Y CONSULTAS DE VALIDACIÓN - ISSUE 2
-- COMPONENTE: Estructura Relacional BOM, Ciclo de Vida y Vigencias Temporales
-- MATRÍCULA: 185003
-- ARCHIVO: BOM/BD/tests/02_test_bom_core_vigencias.sql
-- PRERREQUISITO: Haber ejecutado 01_catalogos_maestros.sql,
--                01_test_catalogos_maestros.sql (datos semilla) y
--                02_bom_core_vigencias.sql
-- ============================================================================

-- Limpieza controlada para permitir re-ejecución idempotente de las pruebas
TRUNCATE TABLE bom_detalle, bom_cabecera RESTART IDENTITY CASCADE;

-- 1. SUITE DE PRUEBAS UNITARIAS AUTOMATIZADAS

DO $$
DECLARE
    v_bom_se_id BIGINT;
    v_bom_pc_v1 BIGINT;
    v_bom_pc_v2_traslape BIGINT;
    v_bom_pc_v2_futura BIGINT;
    v_bom_clonada BIGINT;
    v_bom_vacia BIGINT;
    v_conteo INT;
BEGIN
    RAISE NOTICE '=== INICIANDO SUITE DE PRUEBAS UNITARIAS - ISSUE 2 (185003) ===';

    -- PRUEBA 1 (RN-15 / Integración Issue 1): Rechazo de MP como cabecera BOM

    BEGIN
        INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, usuario_creacion)
        VALUES ('GPU001', 'v1.0', 'PCS', 'ing_185003');
        RAISE EXCEPTION 'FALLO PRUEBA 1: Se permitió crear cabecera BOM para Materia Prima.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-15%' THEN
            RAISE NOTICE '[PASS] PRUEBA 1 (RN-15): Materia Prima rechazada como padre -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- PRUEBA 2 (RN-01): Rechazo al activar un BORRADOR sin componentes

    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, usuario_creacion)
    VALUES ('SE-COOL', 'v0.1-EMPTY', 'PCS', 'ing_185003')
    RETURNING bom_id INTO v_bom_vacia;

    BEGIN
        UPDATE bom_cabecera
        SET estado = 'ACTIVO',
            usuario_aprobacion = 'supervisor_ing',
            fecha_aprobacion = CURRENT_TIMESTAMP
        WHERE bom_id = v_bom_vacia;
        RAISE EXCEPTION 'FALLO PRUEBA 2: Se activó una BOM sin componentes.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-01%' THEN
            RAISE NOTICE '[PASS] PRUEBA 2 (RN-01): Activación de BOM vacía bloqueada -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- PRUEBA 3 (RN-07): Transición inválida BORRADOR -> OBSOLETO

    BEGIN
        UPDATE bom_cabecera
        SET estado = 'OBSOLETO',
            usuario_aprobacion = 'supervisor_ing',
            fecha_aprobacion = CURRENT_TIMESTAMP
        WHERE bom_id = v_bom_vacia;
        RAISE EXCEPTION 'FALLO PRUEBA 3: Se permitió salto directo BORRADOR -> OBSOLETO.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-07%' THEN
            RAISE NOTICE '[PASS] PRUEBA 3 (RN-07): Salto directo BORRADOR -> OBSOLETO bloqueado -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- PRUEBA 4 (RN-03 / RN-04 / Integración Issue 1): Validaciones en bom_detalle

    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, fecha_inicio, fecha_fin, usuario_creacion)
    VALUES ('SE-COOL', 'v1.0', 'PCS', '2026-01-01 00:00:00+00', NULL, 'ing_185003')
    RETURNING bom_id INTO v_bom_se_id;

    -- 4a) Rechazo de cantidad decimal en ítem discreto (TORN-M3)
    BEGIN
        INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
        VALUES (v_bom_se_id, 'TORN-M3', 4.5, 'PCS', 0.0200);
        RAISE EXCEPTION 'FALLO PRUEBA 4a: Se permitió decimal en componente discreto.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-03%' THEN
            RAISE NOTICE '[PASS] PRUEBA 4a (RN-03): Decimal en TORN-M3 rechazado -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- 4b) Rechazo de UOM incompatible (KG para CABLE-AWG cuya base es M)
    BEGIN
        INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
        VALUES (v_bom_se_id, 'CABLE-AWG', 2.0, 'KG', 0.0500);
        RAISE EXCEPTION 'FALLO PRUEBA 4b: Se permitió UOM incompatible KG para cable en M.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-04%' THEN
            RAISE NOTICE '[PASS] PRUEBA 4b (RN-04): UOM incompatible bloqueada -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- 4c) Inserción válida de componentes (entero discreto, decimal continuo y UOM convertible CM->M)
    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma, notas_posicion) VALUES
        (v_bom_se_id, 'TORN-M3',    8.0000,  'PCS', 0.0200, 'Sujeción ventilador'),
        (v_bom_se_id, 'PASTA-TERM', 2.5000,  'ML',  0.0500, 'Aplicación en disipador'),
        (v_bom_se_id, 'CABLE-AWG',  45.0000, 'CM',  0.0300, 'Arnés de energía (CM convertible a M)');

    UPDATE bom_cabecera
    SET estado = 'ACTIVO',
        usuario_aprobacion = 'supervisor_ing',
        fecha_aprobacion = CURRENT_TIMESTAMP
    WHERE bom_id = v_bom_se_id;

    RAISE NOTICE '[PASS] PRUEBA 4c: BOM v1.0 de SE-COOL creada y activada correctamente.';

    -- PRUEBA 5 (RN-08 / Exclusión Temporal GiST): Bloqueo de traslape de versiones ACTIVAS

    -- Crear y activar v1.0 de PC001 vigente todo 2026: [2026-01-01, 2027-01-01)
    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, fecha_inicio, fecha_fin, usuario_creacion)
    VALUES ('PC001', 'v1.0', 'PCS', '2026-01-01 00:00:00+00', '2027-01-01 00:00:00+00', 'ing_185003')
    RETURNING bom_id INTO v_bom_pc_v1;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma) VALUES
        (v_bom_pc_v1, 'SE-COOL', 1, 'PCS', 0.0000),
        (v_bom_pc_v1, 'GPU001',  1, 'PCS', 0.0100),
        (v_bom_pc_v1, 'TORN-M3', 12, 'PCS', 0.0200);

    UPDATE bom_cabecera
    SET estado = 'ACTIVO',
        usuario_aprobacion = 'supervisor_ing',
        fecha_aprobacion = CURRENT_TIMESTAMP
    WHERE bom_id = v_bom_pc_v1;

    -- Intentar activar una versión v1.1 con fechas traslapadas [2026-06-01, 2027-06-01)
    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, fecha_inicio, fecha_fin, usuario_creacion)
    VALUES ('PC001', 'v1.1-OVERLAP', 'PCS', '2026-06-01 00:00:00+00', '2027-06-01 00:00:00+00', 'ing_185003')
    RETURNING bom_id INTO v_bom_pc_v2_traslape;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
    VALUES (v_bom_pc_v2_traslape, 'GPU001', 1, 'PCS', 0.0000);

    BEGIN
        UPDATE bom_cabecera
        SET estado = 'ACTIVO',
            usuario_aprobacion = 'supervisor_ing',
            fecha_aprobacion = CURRENT_TIMESTAMP
        WHERE bom_id = v_bom_pc_v2_traslape;
        RAISE EXCEPTION 'FALLO PRUEBA 5: GiST no bloqueó el traslape temporal de versiones ACTIVAS.';
    EXCEPTION WHEN exclusion_violation THEN
        RAISE NOTICE '[PASS] PRUEBA 5 (RN-08 GiST): Traslape temporal bloqueado por no_traslape_versiones_activas.';
    END;

    -- Activar versión futura contigua v2.0 [2027-01-01, infinity) -> DEBE PERMITIRSE
    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, fecha_inicio, fecha_fin, usuario_creacion)
    VALUES ('PC001', 'v2.0', 'PCS', '2027-01-01 00:00:00+00', NULL, 'ing_185003')
    RETURNING bom_id INTO v_bom_pc_v2_futura;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma) VALUES
        (v_bom_pc_v2_futura, 'SE-COOL', 1, 'PCS', 0.0000),
        (v_bom_pc_v2_futura, 'GPU001',  2, 'PCS', 0.0100);

    UPDATE bom_cabecera
    SET estado = 'ACTIVO',
        usuario_aprobacion = 'supervisor_ing',
        fecha_aprobacion = CURRENT_TIMESTAMP
    WHERE bom_id = v_bom_pc_v2_futura;

    RAISE NOTICE '[PASS] PRUEBA 5b (RN-08 frontera): Versión futura contigua [2027-01-01, inf) activada sin traslape.';

    -- PRUEBA 6 (RN-14): Inmutabilidad de bom_detalle en BOM ACTIVA

    BEGIN
        UPDATE bom_detalle
        SET cantidad = 99
        WHERE bom_id = v_bom_pc_v1 AND component_sku = 'TORN-M3';
        RAISE EXCEPTION 'FALLO PRUEBA 6: Se permitió modificar una línea en BOM ACTIVA.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-14%' THEN
            RAISE NOTICE '[PASS] PRUEBA 6 (RN-14): Edición sobre BOM ACTIVA bloqueada -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- PRUEBA 7 (RN-09): Clonación atómica con fn_clonar_bom hacia BORRADOR

    v_bom_clonada := fn_clonar_bom(v_bom_pc_v1, 'v2.1-DRAFT', 'ing_185003', 'Ajuste de tornillería para revisión 2027');

    SELECT COUNT(*) INTO v_conteo FROM bom_detalle WHERE bom_id = v_bom_clonada;
    ASSERT v_conteo = 3, 'FALLO PRUEBA 7: La BOM clonada debía heredar 3 componentes, heredó: ' || v_conteo;

    -- Verificar que el nuevo borrador sí es editable
    UPDATE bom_detalle SET cantidad = 16 WHERE bom_id = v_bom_clonada AND component_sku = 'TORN-M3';
    RAISE NOTICE '[PASS] PRUEBA 7 (RN-09): Clonación atómica exitosa (ID: %, % componentes heredados y editables).', v_bom_clonada, v_conteo;

    -- PRUEBA 8 (RN-07): Estado OBSOLETO es terminal

    UPDATE bom_cabecera SET estado = 'OBSOLETO' WHERE bom_id = v_bom_pc_v2_futura;

    BEGIN
        UPDATE bom_cabecera SET estado = 'ACTIVO' WHERE bom_id = v_bom_pc_v2_futura;
        RAISE EXCEPTION 'FALLO PRUEBA 8: Se reactivó una BOM en estado OBSOLETO.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-07%' THEN
            RAISE NOTICE '[PASS] PRUEBA 8 (RN-07): Estado terminal OBSOLETO protegido -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    RAISE NOTICE '=== TODAS LAS PRUEBAS UNITARIAS DEL ISSUE 2 PASARON EXITOSAMENTE ===';
END;
$$;

-- 2. CONSULTAS ESPERADAS DEL COMPONENTE (EVIDENCIAS PARA EL PR)

-- Consulta 1: Selección exacta de versión vigente para BOMGraphExplosionAgent
SELECT * FROM fn_obtener_bom_vigente('PC001', '2026-11-29 12:00:00+00');

-- Consulta 2: Versiones BOM actualmente vigentes
SELECT * FROM vw_bom_vigentes_actuales;

-- Consulta 3: Historial completo de revisiones de ingeniería
SELECT * FROM vw_historial_versiones_bom;

-- Consulta 4: Borradores pendientes de aprobación (detecta vacíos vs listos)
SELECT * FROM vw_borradores_pendientes_bom;