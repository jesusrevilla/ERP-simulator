-- ============================================================================
-- PROYECTO INTEGRADOR ERP INTELIGENTE - MÓDULO BILL OF MATERIALS (BOM)
-- COMPONENTE: Issue 3 - Validación DAG (WITH RECURSIVE) y Where-Used
-- MATRÍCULA: 185019
-- RAMA: feature/185019
-- ISSUE: #295
-- ARCHIVO: BOM/BD/03_dag_validation_where_used.sql
-- DEPENDENCIAS: 01_catalogos_maestros.sql y 02_bom_core_vigencias.sql
-- MOTOR: PostgreSQL 14+
-- ============================================================================

-- 1. FUNCIÓN Y TRIGGER DE VALIDACIÓN RECURSIVA DE CICLOS (DAG - RN03 / RN-13)
-- Detecta ciclos indirectos de profundidad N (ej. A -> B -> C -> A) cuando se
-- registra o actualiza una línea en bom_detalle.

CREATE OR REPLACE FUNCTION fn_validar_linea_y_ciclo_dag()
RETURNS TRIGGER AS $$
DECLARE
    v_parent_sku VARCHAR(50);
    v_hay_ciclo BOOLEAN;
    v_ruta_ciclo TEXT;
BEGIN
    SELECT parent_sku
    INTO v_parent_sku
    FROM bom_cabecera
    WHERE bom_id = NEW.bom_id;

    IF v_parent_sku IS NULL THEN
        RAISE EXCEPTION 'Error RN-13: No se encontró la cabecera BOM % para validar ciclo DAG.', NEW.bom_id;
    END IF;

    -- Autoreferencia directa
    IF v_parent_sku = NEW.component_sku THEN
        RAISE EXCEPTION 'Error RN-13: Ciclo directo detectado (% -> %).',
            v_parent_sku, NEW.component_sku;
    END IF;

    -- Recorrido recursivo descendente desde NEW.component_sku:
    -- Si NEW.component_sku ensambla (directa o indirectamente) a v_parent_sku,
    -- agregar (v_parent_sku -> NEW.component_sku) cerraría un ciclo.
    WITH RECURSIVE exploracion_dag AS (
        SELECT
            bd.component_sku AS sku_actual,
            ARRAY[NEW.component_sku::TEXT, bd.component_sku::TEXT] AS ruta,
            1 AS profundidad
        FROM bom_detalle bd
        JOIN bom_cabecera bc ON bc.bom_id = bd.bom_id
        WHERE bc.parent_sku = NEW.component_sku
          AND bc.estado <> 'OBSOLETO'

        UNION ALL

        SELECT
            bd.component_sku AS sku_actual,
            ed.ruta || bd.component_sku::TEXT,
            ed.profundidad + 1
        FROM exploracion_dag ed
        JOIN bom_cabecera bc ON bc.parent_sku = ed.sku_actual
        JOIN bom_detalle bd ON bd.bom_id = bc.bom_id
        WHERE bc.estado <> 'OBSOLETO'
          AND NOT (bd.component_sku::TEXT = ANY(ed.ruta))
          AND ed.profundidad < 50
    )
    SELECT
        EXISTS (SELECT 1 FROM exploracion_dag WHERE sku_actual = v_parent_sku),
        (
            SELECT string_agg(elem, ' -> ')
            FROM unnest(
                (SELECT ARRAY[v_parent_sku::TEXT] || ruta
                 FROM exploracion_dag
                 WHERE sku_actual = v_parent_sku
                 LIMIT 1)
            ) AS elem
        )
    INTO v_hay_ciclo, v_ruta_ciclo;

    IF v_hay_ciclo THEN
        RAISE EXCEPTION 'Error RN-13: Ciclo DAG detectado al agregar % en BOM de % (ruta: %).',
            NEW.component_sku, v_parent_sku, COALESCE(v_ruta_ciclo, v_parent_sku || ' -> ' || NEW.component_sku);
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_validar_linea_y_ciclo_dag ON bom_detalle;
CREATE CONSTRAINT TRIGGER trg_validar_linea_y_ciclo_dag
AFTER INSERT OR UPDATE OF bom_id, component_sku ON bom_detalle
DEFERRABLE INITIALLY IMMEDIATE
FOR EACH ROW
EXECUTE FUNCTION fn_validar_linea_y_ciclo_dag();

COMMENT ON FUNCTION fn_validar_linea_y_ciclo_dag() IS
'Valida recursivamente que insertar o actualizar una línea en bom_detalle no genere ciclos dirigidos (RN03 / RN-13).';


-- 2. FUNCIÓN DE IMPLOSIÓN ASCENDENTE (WHERE-USED - RF03 / RN-12)
-- Dado un SKU de componente o subensamble, devuelve en qué BOMs y productos
-- superiores se utiliza de forma directa o indirecta.

CREATE OR REPLACE FUNCTION fn_bom_where_used(
    p_component_sku VARCHAR(50),
    p_solo_activos BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (
    nivel INT,
    bom_id BIGINT,
    parent_sku VARCHAR(50),
    descripcion_padre VARCHAR(255),
    tipo_item_padre VARCHAR(2),
    version_codigo VARCHAR(20),
    estado_bom VARCHAR(15),
    cantidad_requerida NUMERIC(14, 4),
    uom_id VARCHAR(10),
    ruta_implosion TEXT
) AS $$
BEGIN
    RETURN QUERY
    WITH RECURSIVE where_used_cte AS (
        -- Caso base: uso directo del componente
        SELECT
            1 AS nivel,
            bc.bom_id,
            bc.parent_sku,
            a.descripcion AS descripcion_padre,
            a.tipo_item AS tipo_item_padre,
            bc.version_codigo,
            bc.estado AS estado_bom,
            bd.cantidad AS cantidad_requerida,
            bd.uom_id,
            (p_component_sku::TEXT || ' -> ' || bc.parent_sku::TEXT) AS ruta_implosion,
            ARRAY[p_component_sku::TEXT, bc.parent_sku::TEXT] AS visitados
        FROM bom_detalle bd
        JOIN bom_cabecera bc ON bc.bom_id = bd.bom_id
        JOIN articulos a ON a.sku = bc.parent_sku
        WHERE bd.component_sku = p_component_sku
          AND (NOT p_solo_activos OR bc.estado = 'ACTIVO')

        UNION ALL

        -- Paso recursivo: padres que a su vez son componentes de otras BOMs
        SELECT
            wu.nivel + 1 AS nivel,
            bc.bom_id,
            bc.parent_sku,
            a.descripcion AS descripcion_padre,
            a.tipo_item AS tipo_item_padre,
            bc.version_codigo,
            bc.estado AS estado_bom,
            bd.cantidad AS cantidad_requerida,
            bd.uom_id,
            (wu.ruta_implosion || ' -> ' || bc.parent_sku::TEXT) AS ruta_implosion,
            wu.visitados || bc.parent_sku::TEXT
        FROM where_used_cte wu
        JOIN bom_detalle bd ON bd.component_sku = wu.parent_sku
        JOIN bom_cabecera bc ON bc.bom_id = bd.bom_id
        JOIN articulos a ON a.sku = bc.parent_sku
        WHERE NOT (bc.parent_sku::TEXT = ANY(wu.visitados))
          AND (NOT p_solo_activos OR bc.estado = 'ACTIVO')
          AND wu.nivel < 50
    )
    SELECT
        w.nivel,
        w.bom_id,
        w.parent_sku,
        w.descripcion_padre,
        w.tipo_item_padre,
        w.version_codigo,
        w.estado_bom,
        w.cantidad_requerida,
        w.uom_id,
        w.ruta_implosion
    FROM where_used_cte w
    ORDER BY w.nivel ASC, w.parent_sku ASC, w.bom_id ASC;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION fn_bom_where_used(VARCHAR, BOOLEAN) IS
'Consulta recursiva Where-Used (RF03 / RN-12) para identificar subensambles y productos afectados por un SKU.';
