-- ============================================================================
-- Proyecto Integrador ERP Inteligente - Módulo: Item Master
-- Matrícula: 185105
-- Archivo: item/185105/mejoras.sql
-- Descripción: Trigger de auditoría, vista, procedimiento, pruebas y consultas
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. FUNCIÓN Y TRIGGER DE AUDITORÍA (trg_audit_item_changes)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_audit_item_changes()
RETURNS TRIGGER AS $$
BEGIN
    -- Actualiza siempre la marca temporal
    NEW.updated_at := CURRENT_TIMESTAMP;

    -- Registra en bitácora únicamente si cambia status o standard_cost
    IF OLD.status IS DISTINCT FROM NEW.status
       OR OLD.standard_cost IS DISTINCT FROM NEW.standard_cost THEN

        INSERT INTO item_audit_log (
            item_id,
            action_type,
            old_status,
            new_status,
            old_cost,
            new_cost
        )
        VALUES (
            OLD.item_id,
            CASE
                WHEN OLD.status IS DISTINCT FROM NEW.status
                     AND OLD.standard_cost IS DISTINCT FROM NEW.standard_cost
                    THEN 'STATUS_AND_COST_CHANGE'
                WHEN OLD.status IS DISTINCT FROM NEW.status
                    THEN 'STATUS_CHANGE'
                ELSE 'COST_CHANGE'
            END,
            OLD.status,
            NEW.status,
            OLD.standard_cost,
            NEW.standard_cost
        );
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_item_changes ON items;

CREATE TRIGGER trg_audit_item_changes
BEFORE UPDATE ON items
FOR EACH ROW
EXECUTE FUNCTION fn_audit_item_changes();

-- ----------------------------------------------------------------------------
-- 2. VISTA ANALÍTICA POR CATEGORÍA
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_resumen_items_categoria AS
SELECT
    c.code AS codigo_categoria,
    c.name AS categoria,
    COUNT(i.item_id) FILTER (WHERE i.status = 'ACTIVE') AS articulos_activos,
    COUNT(i.item_id) AS total_articulos,
    ROUND(
        COALESCE(AVG(i.standard_cost) FILTER (WHERE i.status = 'ACTIVE'), 0),
        2
    ) AS costo_promedio_activo
FROM item_categories c
LEFT JOIN items i ON c.category_id = i.category_id
GROUP BY c.category_id, c.code, c.name
ORDER BY c.code;

-- ----------------------------------------------------------------------------
-- 3. PROCEDIMIENTO ALMACENADO PARA ACTUALIZACIÓN CONTROLADA
-- ----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_actualizar_item(
    p_sku VARCHAR,
    p_nuevo_estado VARCHAR DEFAULT NULL,
    p_nuevo_costo NUMERIC DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE items
    SET
        status = COALESCE(p_nuevo_estado, status),
        standard_cost = COALESCE(p_nuevo_costo, standard_cost)
    WHERE sku = p_sku;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe ningún artículo con el SKU: %', p_sku;
    END IF;
END;
$$;

-- ----------------------------------------------------------------------------
-- 4. CARGA DE DATOS DE PRUEBA (SEED)
-- ----------------------------------------------------------------------------
INSERT INTO item_categories (code, name) VALUES
    ('CAT-ELEC', 'Electrónica'),
    ('CAT-MECA', 'Componentes Mecánicos'),
    ('CAT-EMPA', 'Material de Empaque');

INSERT INTO units_of_measure (uom_code, description) VALUES
    ('PZA', 'Pieza individual'),
    ('CAJ', 'Caja estándar'),
    ('KG',  'Kilogramo');

INSERT INTO items (sku, name, category_id, base_uom_id, status, standard_cost, reorder_level) VALUES
    ('SKU-1001', 'Sensor Óptico Industrial V1',  1, 1, 'ACTIVE', 450.00, 15),
    ('SKU-1002', 'Sensor Óptico Industrial V2',  1, 1, 'ACTIVE', 495.50, 10),
    ('SKU-2001', 'Rodamiento Acero 6204',        2, 1, 'ACTIVE',  85.00, 50),
    ('SKU-2002', 'Rodamiento Sellado 6204-2RS',  2, 1, 'ACTIVE',  92.00, 40),
    ('SKU-3001', 'Caja Cartón Corrugado 40x40',  3, 2, 'ACTIVE',   0.00,  0); -- Intencional para prueba de calidad de datos

-- ----------------------------------------------------------------------------
-- 5. PRUEBAS DE TRIGGER Y VALIDACIÓN DE RESTRICCIONES
-- ----------------------------------------------------------------------------

-- 5.1 Actualizaciones válidas que disparan trg_audit_item_changes
CALL sp_actualizar_item('SKU-1001', 'DISCONTINUED', NULL);
CALL sp_actualizar_item('SKU-2001', NULL, 91.50);
CALL sp_actualizar_item('SKU-1002', 'INACTIVE', 510.00);

-- 5.2 Pruebas negativas automatizadas (verifican que PostgreSQL rechace datos inválidos)
DO $$
BEGIN
    -- Prueba A: SKU duplicado (UNIQUE)
    BEGIN
        INSERT INTO items (sku, name, category_id, base_uom_id, status, standard_cost, reorder_level)
        VALUES ('SKU-1001', 'Duplicado', 1, 1, 'ACTIVE', 100.00, 5);
        RAISE EXCEPTION 'FALLÓ Prueba A: permitió SKU duplicado';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'OK Prueba A: restricción UNIQUE bloqueó SKU duplicado.';
    END;

    -- Prueba B: Costo negativo (CHECK)
    BEGIN
        INSERT INTO items (sku, name, category_id, base_uom_id, status, standard_cost, reorder_level)
        VALUES ('SKU-9999', 'Costo Inválido', 1, 1, 'ACTIVE', -10.00, 5);
        RAISE EXCEPTION 'FALLÓ Prueba B: permitió costo negativo';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK Prueba B: restricción CHECK bloqueó costo negativo.';
    END;

    -- Prueba C: Estado inválido (CHECK)
    BEGIN
        UPDATE items SET status = 'DELETED' WHERE sku = 'SKU-2001';
        RAISE EXCEPTION 'FALLÓ Prueba C: permitió estado no válido';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK Prueba C: restricción CHECK bloqueó estado inválido.';
    END;

    -- Prueba D: Eliminación de categoría en uso (FOREIGN KEY ON DELETE RESTRICT)
    BEGIN
        DELETE FROM item_categories WHERE code = 'CAT-ELEC';
        RAISE EXCEPTION 'FALLÓ Prueba D: permitió borrar categoría con artículos';
    EXCEPTION WHEN restrict_violation OR foreign_key_violation THEN
        RAISE NOTICE 'OK Prueba D: FOREIGN KEY ON DELETE RESTRICT protegió la categoría.';
    END;
END $$;

-- Consulta 1: Validación de calidad de datos (artículos activos con costo o reorden en 0)
SELECT
    i.sku,
    i.name,
    c.name AS categoria,
    i.standard_cost,
    i.reorder_level
FROM items i
JOIN item_categories c ON i.category_id = c.category_id
WHERE i.status = 'ACTIVE'
  AND (i.standard_cost = 0 OR i.reorder_level = 0);

-- Consulta 2: Historial de auditoría de cambios críticos
SELECT
    a.audit_id,
    i.sku,
    i.name,
    a.action_type,
    a.old_status,
    a.new_status,
    a.old_cost,
    a.new_cost,
    a.changed_at
FROM item_audit_log a
JOIN items i ON a.item_id = i.item_id
ORDER BY a.changed_at DESC, a.audit_id DESC;

-- Consulta 3: Resumen de artículos activos y costo promedio por categoría
SELECT * FROM vw_resumen_items_categoria;
