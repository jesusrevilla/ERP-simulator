-- ============================================================================
-- PRUEBAS UNITARIAS Y CONSULTAS DE VALIDACIÓN - ISSUE 3 (#295)
-- COMPONENTE: Validación DAG (WITH RECURSIVE) y Where-Used
-- MATRÍCULA: 185019
-- RAMA: feature/185019
-- ARCHIVO: BOM/BD/tests/03_test_dag_where_used.sql
-- PRERREQUISITO: Ejecutar 01_catalogos_maestros.sql, 02_bom_core_vigencias.sql
--                y 03_dag_validation_where_used.sql.
-- ============================================================================

DO $$
DECLARE
    v_bom_se_a BIGINT;
    v_bom_se_b BIGINT;
    v_bom_se_c BIGINT;
    v_bom_pt_raiz BIGINT;
    v_conteo_where_used INT;
BEGIN
    RAISE NOTICE '=== INICIANDO SUITE DE PRUEBAS UNITARIAS - ISSUE 3 (185019 / #295) ===';

    -- Preparar unidad de medida base si no existe
    INSERT INTO unidades_medida (uom_id, nombre, dimension, precision_decimales, activo)
    VALUES ('PCS', 'Pieza', 'CONTEO', 0, TRUE)
    ON CONFLICT (uom_id) DO NOTHING;

    -- Preparar artículos y subensambles de prueba si no existen
    INSERT INTO articulos (sku, descripcion, tipo_item, uom_base_id, es_discreto, costo_estandar, activo) VALUES
        ('GPU001', 'Componente Base Prueba GPU001', 'MP', 'PCS', TRUE, 100.0000, TRUE),
        ('SE-DAG-A', 'Subensamble DAG Nivel A', 'SE', 'PCS', TRUE, 0.0000, TRUE),
        ('SE-DAG-B', 'Subensamble DAG Nivel B', 'SE', 'PCS', TRUE, 0.0000, TRUE),
        ('SE-DAG-C', 'Subensamble DAG Nivel C', 'SE', 'PCS', TRUE, 0.0000, TRUE),
        ('PT-DAG-1', 'Producto Terminado DAG 1', 'PT', 'PCS', TRUE, 0.0000, TRUE)
    ON CONFLICT (sku) DO NOTHING;

    -- Limpiar BOMs de prueba anteriores para ejecutar de forma repetible
    DELETE FROM bom_detalle WHERE bom_id IN (
        SELECT bom_id FROM bom_cabecera
        WHERE parent_sku IN ('SE-DAG-A', 'SE-DAG-B', 'SE-DAG-C', 'PT-DAG-1')
    );
    DELETE FROM bom_cabecera
    WHERE parent_sku IN ('SE-DAG-A', 'SE-DAG-B', 'SE-DAG-C', 'PT-DAG-1');

    -- PRUEBA 1 (RN-13): Construcción de cadena válida PT-DAG-1 -> SE-DAG-A -> SE-DAG-B -> SE-DAG-C
    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, usuario_creacion)
    VALUES ('SE-DAG-C', 'v1.0-draft', 'PCS', 'ing_185019')
    RETURNING bom_id INTO v_bom_se_c;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
    VALUES (v_bom_se_c, 'GPU001', 1, 'PCS', 0.0000);

    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, usuario_creacion)
    VALUES ('SE-DAG-B', 'v1.0-draft', 'PCS', 'ing_185019')
    RETURNING bom_id INTO v_bom_se_b;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
    VALUES (v_bom_se_b, 'SE-DAG-C', 2, 'PCS', 0.0100);

    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, usuario_creacion)
    VALUES ('SE-DAG-A', 'v1.0-draft', 'PCS', 'ing_185019')
    RETURNING bom_id INTO v_bom_se_a;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
    VALUES (v_bom_se_a, 'SE-DAG-B', 1, 'PCS', 0.0200);

    INSERT INTO bom_cabecera (parent_sku, version_codigo, uom_id, usuario_creacion)
    VALUES ('PT-DAG-1', 'v1.0-draft', 'PCS', 'ing_185019')
    RETURNING bom_id INTO v_bom_pt_raiz;

    INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
    VALUES (v_bom_pt_raiz, 'SE-DAG-A', 1, 'PCS', 0.0000);

    RAISE NOTICE '[PASS] PRUEBA 1: Cadena jerárquica acíclica creada correctamente.';

    -- PRUEBA 2 (RN-13): Bloqueo de ciclo indirecto de profundidad N (SE-DAG-C -> SE-DAG-A)
    BEGIN
        INSERT INTO bom_detalle (bom_id, component_sku, cantidad, uom_id, scrap_merma)
        VALUES (v_bom_se_c, 'SE-DAG-A', 1, 'PCS', 0.0000);
        RAISE EXCEPTION 'FALLO PRUEBA 2: Se permitió insertar un ciclo indirecto SE-DAG-C -> SE-DAG-A.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-13%' THEN
            RAISE NOTICE '[PASS] PRUEBA 2 (RN-13): Ciclo indirecto bloqueado -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- PRUEBA 3 (RF03 / RN-12): Implosión ascendente Where-Used para GPU001
    SELECT COUNT(*) INTO v_conteo_where_used
    FROM fn_bom_where_used('GPU001', FALSE)
    WHERE parent_sku IN ('SE-DAG-C', 'SE-DAG-B', 'SE-DAG-A', 'PT-DAG-1');

    ASSERT v_conteo_where_used >= 3,
        'FALLO PRUEBA 3: Se esperaban al menos 3 ancestros en Where-Used para GPU001, encontrados: ' || v_conteo_where_used;
    RAISE NOTICE '[PASS] PRUEBA 3 (RN-12): fn_bom_where_used detectó % niveles/padres afectados por GPU001.', v_conteo_where_used;

    RAISE NOTICE '=== TODAS LAS PRUEBAS UNITARIAS DEL ISSUE 3 PASARON EXITOSAMENTE ===';
END;
$$;

-- Consultas de evidencia para el Pull Request
SELECT * FROM fn_bom_where_used('GPU001', FALSE);
SELECT * FROM fn_bom_where_used('SE-DAG-C', FALSE);
