-- ============================================================================
-- PRUEBAS UNITARIAS Y CONSULTAS DE VALIDACIÓN - ISSUE 1
-- COMPONENTE: Catálogos Maestros, UOM y Validación de Dominio
-- ARCHIVO: database/tests/01_test_catalogos_maestros.sql
-- COBERTURA: PU01, PU07, PU-BOM-001, PU-BOM-002, PU-BOM-004, PU-BOM-007, RN-03
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. CARGA DE DATOS SEMILLA DE PRUEBA (IDEMPOTENTE)
-- ----------------------------------------------------------------------------
INSERT INTO unidades_medida (uom_id, nombre, dimension, precision_decimales) VALUES
    ('PCS', 'Pieza', 'CONTEO', 0),
    ('KG',  'Kilogramo', 'MASA', 4),
    ('G',   'Gramo', 'MASA', 2),
    ('M',   'Metro', 'LONGITUD', 4),
    ('CM',  'Centímetro', 'LONGITUD', 2),
    ('ML',  'Mililitro', 'VOLUMEN', 2)
ON CONFLICT (uom_id) DO NOTHING;

INSERT INTO articulos (sku, descripcion, tipo_item, uom_base_id, es_discreto, costo_estandar, activo) VALUES
    ('PC001',       'Computadora de Escritorio Gamer Alpha', 'PT', 'PCS', TRUE,  0.0000,   TRUE),
    ('SE-COOL',     'Subensamble Kit de Enfriamiento',       'SE', 'PCS', TRUE,  0.0000,   TRUE),
    ('GPU001',      'Tarjeta Gráfica RTX',                   'MP', 'PCS', TRUE,  500.0000, TRUE),
    ('TORN-M3',     'Tornillo Chasis M3',                    'MP', 'PCS', TRUE,  0.1000,   TRUE),
    ('PASTA-TERM',  'Pasta Térmica Conductiva',              'MP', 'ML',  FALSE, 1.5000,   TRUE),
    ('CABLE-AWG',   'Cable Eléctrico Calibre 18',            'MP', 'M',   FALSE, 0.8000,   TRUE),
    ('MP-INACTIVO', 'Componente Descontinuado',              'MP', 'PCS', TRUE,  10.0000,  FALSE),
    ('MP-SINCOSTO', 'Tornillo Pendiente de Costeo',          'MP', 'PCS', TRUE,  0.0000,   TRUE)
ON CONFLICT (sku) DO NOTHING;

INSERT INTO conversiones_uom (uom_origen_id, uom_destino_id, factor_multiplicador, sku_especifico) VALUES
    ('G',  'KG', 0.00100000, NULL),
    ('CM', 'M',  0.01000000, NULL)
ON CONFLICT DO NOTHING;

-- ----------------------------------------------------------------------------
-- 2. SUITE DE PRUEBAS UNITARIAS AUTOMATIZADAS
-- ----------------------------------------------------------------------------
DO $$
DECLARE
    v_resultado_bool BOOLEAN;
    v_resultado_num NUMERIC(18, 6);
BEGIN
    RAISE NOTICE '=== INICIANDO SUITE DE PRUEBAS UNITARIAS - ISSUE 1 ===';

    -- ------------------------------------------------------------------------
    -- PU-BOM-001: Rechazo de Materia Prima (MP) como SKU padre (RN-01 / RN-15)
    -- ------------------------------------------------------------------------
    BEGIN
        PERFORM fn_validar_sku_padre('GPU001');
        RAISE EXCEPTION 'FALLO PU-BOM-001: Se permitió una MP como producto padre.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-15%' THEN
            RAISE NOTICE '[PASS] PU-BOM-001: Materia Prima rechazada como padre -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- ------------------------------------------------------------------------
    -- PU-BOM-002: Aceptación de Producto Terminado (PT) y Subensamble (SE)
    -- ------------------------------------------------------------------------
    v_resultado_bool := fn_validar_sku_padre('PC001');
    ASSERT v_resultado_bool = TRUE, 'FALLO PU-BOM-002: PT válido fue rechazado.';
    v_resultado_bool := fn_validar_sku_padre('SE-COOL');
    ASSERT v_resultado_bool = TRUE, 'FALLO PU-BOM-002: SE válido fue rechazado.';
    RAISE NOTICE '[PASS] PU-BOM-002: Artículos PT y SE aceptados como padres.';

    -- ------------------------------------------------------------------------
    -- PU01 / PU-BOM-004: Rechazo de cantidad <= 0
    -- ------------------------------------------------------------------------
    BEGIN
        PERFORM fn_validar_cantidad_articulo('GPU001', 0);
        RAISE EXCEPTION 'FALLO PU01: Se aceptó cantidad cero.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-03%' THEN
            RAISE NOTICE '[PASS] PU01 (cantidad 0): Rechazada -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    BEGIN
        PERFORM fn_validar_cantidad_articulo('GPU001', -2);
        RAISE EXCEPTION 'FALLO PU01: Se aceptó cantidad negativa.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-03%' THEN
            RAISE NOTICE '[PASS] PU01 (cantidad -2): Rechazada -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    -- ------------------------------------------------------------------------
    -- RN-03: Rechazo de decimales en ítem discreto y aceptación en consumible
    -- ------------------------------------------------------------------------
    BEGIN
        PERFORM fn_validar_cantidad_articulo('GPU001', 1.5);
        RAISE EXCEPTION 'FALLO RN-03: Se permitió decimal en artículo discreto.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%discreto/indivisible%' THEN
            RAISE NOTICE '[PASS] RN-03 (discreto): Decimal rechazado -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    v_resultado_bool := fn_validar_cantidad_articulo('PASTA-TERM', 2.75);
    ASSERT v_resultado_bool = TRUE, 'FALLO RN-03: No se aceptó decimal en artículo consumible.';
    RAISE NOTICE '[PASS] RN-03 (consumible): Cantidad decimal 2.75 ML aceptada en PASTA-TERM.';

    -- ------------------------------------------------------------------------
    -- PU07 / PU-BOM-007: Conversión válida (500 g -> 0.5 kg) e incompatible (kg -> m)
    -- ------------------------------------------------------------------------
    v_resultado_num := fn_convertir_uom(500, 'G', 'KG');
    ASSERT v_resultado_num = 0.500000, 'FALLO PU07: 500 G a KG debió ser 0.5, obtenido: ' || v_resultado_num;
    RAISE NOTICE '[PASS] PU07 (directa): 500 G = % KG.', v_resultado_num;

    -- Prueba de conversión inversa automática (2 KG -> 2000 G)
    v_resultado_num := fn_convertir_uom(2, 'KG', 'G');
    ASSERT v_resultado_num = 2000.000000, 'FALLO PU07 inversa: 2 KG a G debió ser 2000.';
    RAISE NOTICE '[PASS] PU07 (inversa): 2 KG = % G.', v_resultado_num;

    -- Prueba de conversión incompatible (KG -> M)
    BEGIN
        PERFORM fn_convertir_uom(10, 'KG', 'M');
        RAISE EXCEPTION 'FALLO PU07: Se permitió convertir KG a M.';
    EXCEPTION WHEN OTHERS THEN
        IF SQLERRM LIKE '%Error RN-04%' THEN
            RAISE NOTICE '[PASS] PU07 / PU-BOM-007 (incompatible): Rechazada -> %', SQLERRM;
        ELSE
            RAISE;
        END IF;
    END;

    RAISE NOTICE '=== TODAS LAS PRUEBAS UNITARIAS DEL ISSUE 1 PASARON EXITOSAMENTE ===';
END;
$$;

-- ----------------------------------------------------------------------------
-- 3. CONSULTAS ESPERADAS DEL COMPONENTE (EVIDENCIA DE EJECUCIÓN)
-- ----------------------------------------------------------------------------

-- Consulta 1: Alimentación del diccionario items_master para BOMGraphExplosionAgent
SELECT * FROM vw_items_master_agente ORDER BY tipo_item, sku;

-- Consulta 2: Artículos elegibles como padres de una BOM (PT y SE activos)
SELECT * FROM vw_articulos_padres_elegibles;

-- Consulta 3: Reporte de calidad de datos maestros (inactivos o MP sin costo)
SELECT * FROM vw_alertas_calidad_articulos;