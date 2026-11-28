-- ============================================================================
-- PROYECTO INTEGRADOR ERP INTELIGENTE - MÓDULO BILL OF MATERIALS (BOM)
-- COMPONENTE: Issue 1 - Catálogos Maestros, UOM y Validación de Dominio
-- ARCHIVO: database/01_catalogos_maestros.sql
-- MOTOR: PostgreSQL 14+
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. CATÁLOGO DE UNIDADES DE MEDIDA (UOM)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS unidades_medida (
    uom_id VARCHAR(10) PRIMARY KEY,
    nombre VARCHAR(50) NOT NULL,
    dimension VARCHAR(20) NOT NULL
        CHECK (dimension IN ('LONGITUD', 'MASA', 'VOLUMEN', 'CONTEO', 'TIEMPO')),
    precision_decimales SMALLINT NOT NULL DEFAULT 0
        CHECK (precision_decimales >= 0 AND precision_decimales <= 6),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE unidades_medida IS 'Catálogo maestro de unidades de medida (UOM) agrupadas por dimensión física.';

-- ----------------------------------------------------------------------------
-- 2. MAESTRO DE ARTÍCULOS (ITEM MASTER)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS articulos (
    sku VARCHAR(50) PRIMARY KEY,
    descripcion VARCHAR(255) NOT NULL,
    tipo_item VARCHAR(2) NOT NULL
        CHECK (tipo_item IN ('PT', 'SE', 'MP')),
    -- PT = Producto Terminado, SE = Subensamble, MP = Materia Prima
    uom_base_id VARCHAR(10) NOT NULL
        REFERENCES unidades_medida(uom_id) ON DELETE RESTRICT,
    es_discreto BOOLEAN NOT NULL DEFAULT TRUE,
    -- TRUE: solo cantidades enteras (ej. CPU, tornillos); FALSE: permite decimales (ej. pasta térmica, cable)
    costo_estandar NUMERIC(14, 4) NOT NULL DEFAULT 0.0000
        CHECK (costo_estandar >= 0),
    tamano_lote_minimo NUMERIC(14, 4) NOT NULL DEFAULT 1.0000
        CHECK (tamano_lote_minimo > 0),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE articulos IS 'Maestro de artículos con tipología estricta (PT, SE, MP) y control de discreción.';

-- ----------------------------------------------------------------------------
-- 3. CONVERSIONES DE UNIDADES DE MEDIDA (UOM)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversiones_uom (
    conversion_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    uom_origen_id VARCHAR(10) NOT NULL
        REFERENCES unidades_medida(uom_id) ON DELETE RESTRICT,
    uom_destino_id VARCHAR(10) NOT NULL
        REFERENCES unidades_medida(uom_id) ON DELETE RESTRICT,
    factor_multiplicador NUMERIC(18, 8) NOT NULL
        CHECK (factor_multiplicador > 0),
    sku_especifico VARCHAR(50) NULL
        REFERENCES articulos(sku) ON DELETE RESTRICT,
    -- NULL = conversión genérica por dimensión; con SKU = equivalencia específica autorizada (RN02)
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_distintas_unidades CHECK (uom_origen_id <> uom_destino_id)
);

COMMENT ON TABLE conversiones_uom IS 'Factores de equivalencia genéricos y específicos por SKU entre unidades de medida.';

-- Unicidad diferenciada para conversiones genéricas (sku_especifico IS NULL) y específicas
CREATE UNIQUE INDEX IF NOT EXISTS uq_conversion_generica
    ON conversiones_uom (uom_origen_id, uom_destino_id)
    WHERE sku_especifico IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_conversion_especifica
    ON conversiones_uom (uom_origen_id, uom_destino_id, sku_especifico)
    WHERE sku_especifico IS NOT NULL;

-- ----------------------------------------------------------------------------
-- 4. ÍNDICES DE RENDIMIENTO
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_articulos_tipo_activo
    ON articulos (tipo_item)
    WHERE activo = TRUE;

CREATE INDEX IF NOT EXISTS idx_articulos_padres_elegibles
    ON articulos (sku, uom_base_id)
    WHERE activo = TRUE AND tipo_item IN ('PT', 'SE');

CREATE INDEX IF NOT EXISTS idx_conversiones_lookup
    ON conversiones_uom (uom_origen_id, uom_destino_id, sku_especifico);

-- ----------------------------------------------------------------------------
-- 5. TRIGGER DE ACTUALIZACIÓN DE TIMESTAMP EN ARTÍCULOS
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_actualizar_timestamp_articulos()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_articulos_updated_at ON articulos;
CREATE TRIGGER trg_articulos_updated_at
BEFORE UPDATE ON articulos
FOR EACH ROW EXECUTE FUNCTION trg_actualizar_timestamp_articulos();

-- ----------------------------------------------------------------------------
-- 6. FUNCIONES DE VALIDACIÓN DE DOMINIO (RN-01, RN-02, RN-03, RN-04, RN-15)
-- ----------------------------------------------------------------------------

-- RN-01 / RN-15: Valida que un SKU exista, esté activo y sea elegible como padre (PT o SE)
CREATE OR REPLACE FUNCTION fn_validar_sku_padre(p_sku VARCHAR(50))
RETURNS BOOLEAN AS $$
DECLARE
    v_tipo VARCHAR(2);
    v_activo BOOLEAN;
BEGIN
    SELECT tipo_item, activo
    INTO v_tipo, v_activo
    FROM articulos
    WHERE sku = p_sku;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Error RN-01: El artículo % no existe en el catálogo maestro.', p_sku;
    END IF;

    IF NOT v_activo THEN
        RAISE EXCEPTION 'Error RN-01: El artículo % se encuentra inactivo en el catálogo maestro.', p_sku;
    END IF;

    IF v_tipo = 'MP' THEN
        RAISE EXCEPTION 'Error RN-15: Una Materia Prima (MP) [%] no puede ser producto padre de una BOM.', p_sku;
    END IF;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

-- RN-03: Valida cantidad > 0 y exige enteros positivos para artículos discretos
CREATE OR REPLACE FUNCTION fn_validar_cantidad_articulo(
    p_sku VARCHAR(50),
    p_cantidad NUMERIC(14, 4)
)
RETURNS BOOLEAN AS $$
DECLARE
    v_es_discreto BOOLEAN;
    v_activo BOOLEAN;
BEGIN
    IF p_cantidad IS NULL OR p_cantidad <= 0 THEN
        RAISE EXCEPTION 'Error RN-03: La cantidad debe ser estrictamente mayor a cero (recibido: %).', p_cantidad;
    END IF;

    SELECT es_discreto, activo
    INTO v_es_discreto, v_activo
    FROM articulos
    WHERE sku = p_sku;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Error RN-02: El artículo % no existe en el catálogo maestro.', p_sku;
    END IF;

    IF NOT v_activo THEN
        RAISE EXCEPTION 'Error RN-02: El artículo % está inactivo.', p_sku;
    END IF;

    IF v_es_discreto AND p_cantidad <> TRUNC(p_cantidad) THEN
        RAISE EXCEPTION 'Error RN-03: El artículo % es discreto/indivisible y no admite decimales (recibido: %).', p_sku, p_cantidad;
    END IF;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

-- RN-02 / RN-04: Convierte cantidades validando compatibilidad dimensional o conversión autorizada
CREATE OR REPLACE FUNCTION fn_convertir_uom(
    p_cantidad NUMERIC(14, 4),
    p_uom_origen VARCHAR(10),
    p_uom_destino VARCHAR(10),
    p_sku VARCHAR(50) DEFAULT NULL
)
RETURNS NUMERIC(18, 6) AS $$
DECLARE
    v_dim_origen VARCHAR(20);
    v_dim_destino VARCHAR(20);
    v_factor NUMERIC(18, 8);
BEGIN
    IF p_cantidad IS NULL OR p_cantidad <= 0 THEN
        RAISE EXCEPTION 'Error RN-02: La cantidad a convertir debe ser mayor a cero.';
    END IF;

    SELECT dimension INTO v_dim_origen FROM unidades_medida WHERE uom_id = p_uom_origen AND activo = TRUE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Error RN-04: Unidad de medida origen % inexistente o inactiva.', p_uom_origen;
    END IF;

    SELECT dimension INTO v_dim_destino FROM unidades_medida WHERE uom_id = p_uom_destino AND activo = TRUE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Error RN-04: Unidad de medida destino % inexistente o inactiva.', p_uom_destino;
    END IF;

    -- Misma unidad: sin conversión
    IF p_uom_origen = p_uom_destino THEN
        RETURN ROUND(p_cantidad, 6);
    END IF;

    -- 1. Buscar conversión específica autorizada para el SKU
    IF p_sku IS NOT NULL THEN
        SELECT factor_multiplicador INTO v_factor
        FROM conversiones_uom
        WHERE uom_origen_id = p_uom_origen
          AND uom_destino_id = p_uom_destino
          AND sku_especifico = p_sku;

        IF FOUND THEN
            RETURN ROUND(p_cantidad * v_factor, 6);
        END IF;
    END IF;

    -- 2. Si no hay conversión específica por SKU, exigir misma dimensión física
    IF v_dim_origen <> v_dim_destino THEN
        RAISE EXCEPTION 'Error RN-04: Conversión incompatible entre % (%) y % (%) sin equivalencia autorizada.',
            p_uom_origen, v_dim_origen, p_uom_destino, v_dim_destino;
    END IF;

    -- 3. Buscar conversión genérica directa
    SELECT factor_multiplicador INTO v_factor
    FROM conversiones_uom
    WHERE uom_origen_id = p_uom_origen
      AND uom_destino_id = p_uom_destino
      AND sku_especifico IS NULL;

    IF FOUND THEN
        RETURN ROUND(p_cantidad * v_factor, 6);
    END IF;

    -- 4. Buscar conversión genérica inversa (1 / factor)
    SELECT factor_multiplicador INTO v_factor
    FROM conversiones_uom
    WHERE uom_origen_id = p_uom_destino
      AND uom_destino_id = p_uom_origen
      AND sku_especifico IS NULL;

    IF FOUND THEN
        RETURN ROUND(p_cantidad / v_factor, 6);
    END IF;

    RAISE EXCEPTION 'Error RN-02: No existe factor de conversión registrado entre % y %.', p_uom_origen, p_uom_destino;
END;
$$ LANGUAGE plpgsql;

-- ----------------------------------------------------------------------------
-- 7. VISTAS DE CONSUMO PARA EL AGENTE IA (BOMGraphExplosionAgent) Y CALIDAD
-- ----------------------------------------------------------------------------

-- Vista exacta para hidratar el diccionario items_master del BOMGraphExplosionAgent
CREATE OR REPLACE VIEW vw_items_master_agente AS
SELECT
    a.sku,
    a.descripcion,
    a.tipo_item,
    a.uom_base_id AS uom_base,
    u.dimension,
    a.es_discreto,
    a.activo,
    a.costo_estandar AS costo
FROM articulos a
JOIN unidades_medida u ON a.uom_base_id = u.uom_id
WHERE a.activo = TRUE;

-- Vista de artículos elegibles como cabecera de BOM (solo PT y SE activos)
CREATE OR REPLACE VIEW vw_articulos_padres_elegibles AS
SELECT
    a.sku,
    a.descripcion,
    a.tipo_item,
    a.uom_base_id,
    a.costo_estandar
FROM articulos a
WHERE a.activo = TRUE
  AND a.tipo_item IN ('PT', 'SE')
ORDER BY a.tipo_item, a.sku;

-- Vista de control de calidad de datos maestros
CREATE OR REPLACE VIEW vw_alertas_calidad_articulos AS
SELECT
    a.sku,
    a.descripcion,
    a.tipo_item,
    a.costo_estandar,
    a.activo,
    CASE
        WHEN NOT a.activo THEN 'ARTICULO_INACTIVO'
        WHEN a.tipo_item = 'MP' AND a.costo_estandar = 0 THEN 'MP_SIN_COSTO_ESTANDAR'
        ELSE 'OK'
    END AS estado_calidad
FROM articulos a
WHERE NOT a.activo
   OR (a.tipo_item = 'MP' AND a.costo_estandar = 0);