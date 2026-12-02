-- ============================================================================
-- PROYECTO INTEGRADOR ERP INTELIGENTE - MÓDULO BILL OF MATERIALS (BOM)
-- COMPONENTE: Issue 2 - Estructura Relacional BOM, Ciclo de Vida y Vigencias
-- MATRÍCULA: 185003
-- RAMA: feature/185003
-- DEPENDENCIAS: Requiere ejecución previa de 01_catalogos_maestros.sql
-- MOTOR: PostgreSQL 14+
-- ============================================================================

-- Extensión necesaria para restricciones de exclusión temporal (GiST)
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 1. CABECERA DEL BILL OF MATERIALS (BOM_CABECERA)

CREATE TABLE IF NOT EXISTS bom_cabecera (
    bom_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_sku VARCHAR(50) NOT NULL
        REFERENCES articulos(sku) ON DELETE RESTRICT,
    version_codigo VARCHAR(20) NOT NULL,
    cantidad_base NUMERIC(14, 4) NOT NULL DEFAULT 1.0000
        CHECK (cantidad_base > 0),
    uom_id VARCHAR(10) NOT NULL
        REFERENCES unidades_medida(uom_id) ON DELETE RESTRICT,
    estado VARCHAR(15) NOT NULL DEFAULT 'BORRADOR'
        CHECK (estado IN ('BORRADOR', 'ACTIVO', 'INACTIVO', 'OBSOLETO')),
    fecha_inicio TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_fin TIMESTAMPTZ NULL,
    notas_ingenieria TEXT NULL,
    usuario_creacion VARCHAR(100) NOT NULL,
    usuario_aprobacion VARCHAR(100) NULL,
    fecha_aprobacion TIMESTAMPTZ NULL,
    version_concurrencia INT NOT NULL DEFAULT 1
        CHECK (version_concurrencia >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_parent_version UNIQUE (parent_sku, version_codigo),
    CONSTRAINT chk_rango_fechas CHECK (fecha_fin IS NULL OR fecha_fin > fecha_inicio),
    CONSTRAINT chk_auditoria_aprobacion CHECK (
        (estado = 'BORRADOR' AND usuario_aprobacion IS NULL AND fecha_aprobacion IS NULL) OR
        (estado <> 'BORRADOR' AND usuario_aprobacion IS NOT NULL AND fecha_aprobacion IS NOT NULL)
    ),

    -- RN06 / RN-08: Impide el traslape de vigencias entre versiones ACTIVAS del mismo SKU padre
    CONSTRAINT no_traslape_versiones_activas
        EXCLUDE USING gist (
            parent_sku WITH =,
            tstzrange(fecha_inicio, COALESCE(fecha_fin, 'infinity'::TIMESTAMPTZ), '[)') WITH &&
        ) WHERE (estado = 'ACTIVO')
);

COMMENT ON TABLE bom_cabecera IS 'Encabezado de versiones de Lista de Materiales con ciclo de vida y control de vigencia temporal sin traslapes.';

-- 2. DETALLE DEL BILL OF MATERIALS (BOM_DETALLE)

CREATE TABLE IF NOT EXISTS bom_detalle (
    linea_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bom_id BIGINT NOT NULL
        REFERENCES bom_cabecera(bom_id) ON DELETE RESTRICT,
    component_sku VARCHAR(50) NOT NULL
        REFERENCES articulos(sku) ON DELETE RESTRICT,
    cantidad NUMERIC(14, 4) NOT NULL
        CHECK (cantidad > 0),
    uom_id VARCHAR(10) NOT NULL
        REFERENCES unidades_medida(uom_id) ON DELETE RESTRICT,
    scrap_merma NUMERIC(5, 4) NOT NULL DEFAULT 0.0000
        CHECK (scrap_merma >= 0.0000 AND scrap_merma < 1.0000),
    notas_posicion VARCHAR(100) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_bom_componente UNIQUE (bom_id, component_sku)
);

COMMENT ON TABLE bom_detalle IS 'Líneas de componentes requeridos por cabecera BOM con cantidad estándar, merma [0, 1) y UOM.';

-- 3. ÍNDICES DE RENDIMIENTO (EXPLOSIÓN, VIGENCIAS Y GRAFO DAG)

CREATE INDEX IF NOT EXISTS idx_bom_cabecera_vigencia
    ON bom_cabecera (parent_sku, estado, fecha_inicio, fecha_fin);

CREATE INDEX IF NOT EXISTS idx_bom_cabecera_borradores
    ON bom_cabecera (parent_sku, created_at DESC)
    WHERE estado = 'BORRADOR';

CREATE INDEX IF NOT EXISTS idx_bom_detalle_cabecera
    ON bom_detalle (bom_id);

CREATE INDEX IF NOT EXISTS idx_bom_detalle_componente
    ON bom_detalle (component_sku);

-- 4. TRIGGERS DE INTEGRIDAD, CICLO DE VIDA E INMUTABILIDAD

-- 4.1 Validación de cabecera BOM apoyada en el catálogo maestro (Issue 1)
CREATE OR REPLACE FUNCTION trg_validar_cabecera_bom()
RETURNS TRIGGER AS $$
DECLARE
    v_uom_base VARCHAR(10);
BEGIN
    -- Delega validación de existencia, estado activo y prohibición de MP al Issue 1
    PERFORM fn_validar_sku_padre(NEW.parent_sku);

    -- Verifica coherencia con la UOM base del artículo padre
    SELECT uom_base_id INTO v_uom_base
    FROM articulos
    WHERE sku = NEW.parent_sku;

    IF NEW.uom_id <> v_uom_base THEN
        RAISE EXCEPTION 'Error RN-02: La UOM de la cabecera (%) debe coincidir con la UOM base del artículo padre % (%).',
            NEW.uom_id, NEW.parent_sku, v_uom_base;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        -- Impide alterar parent_sku o versión de una cabecera que ya dejó de ser BORRADOR
        IF OLD.estado <> 'BORRADOR' AND (
            NEW.parent_sku <> OLD.parent_sku OR
            NEW.version_codigo <> OLD.version_codigo OR
            NEW.cantidad_base <> OLD.cantidad_base OR
            NEW.uom_id <> OLD.uom_id
        ) THEN
            RAISE EXCEPTION 'Error RN-14: No se pueden alterar atributos estructurales de la BOM % en estado %. Clone hacia un nuevo BORRADOR.',
                OLD.bom_id, OLD.estado;
        END IF;

        NEW.updated_at := CURRENT_TIMESTAMP;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_cabecera_bom ON bom_cabecera;
CREATE TRIGGER trg_check_cabecera_bom
BEFORE INSERT OR UPDATE ON bom_cabecera
FOR EACH ROW EXECUTE FUNCTION trg_validar_cabecera_bom();

-- 4.2 Máquina de estados estricta del ciclo de vida (RN05 / RN-07)
CREATE OR REPLACE FUNCTION trg_validar_transicion_estados_bom()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.estado = NEW.estado THEN
        RETURN NEW;
    END IF;

    IF OLD.estado = 'OBSOLETO' THEN
        RAISE EXCEPTION 'Error RN-07: El estado OBSOLETO es terminal. No se permiten cambios posteriores sobre la BOM %.', OLD.bom_id;
    END IF;

    IF OLD.estado = 'BORRADOR' AND NEW.estado <> 'ACTIVO' THEN
        RAISE EXCEPTION 'Error RN-07: Un BORRADOR solo puede transicionar directamente a ACTIVO (intentado: %).', NEW.estado;
    END IF;

    IF OLD.estado = 'ACTIVO' AND NEW.estado NOT IN ('INACTIVO', 'OBSOLETO') THEN
        RAISE EXCEPTION 'Error RN-07: Una versión ACTIVA solo puede pasar a INACTIVO u OBSOLETO (intentado: %).', NEW.estado;
    END IF;

    IF OLD.estado = 'INACTIVO' AND NEW.estado NOT IN ('ACTIVO', 'OBSOLETO') THEN
        RAISE EXCEPTION 'Error RN-07: Una versión INACTIVA solo puede pasar a ACTIVO u OBSOLETO (intentado: %).', NEW.estado;
    END IF;

    -- Regla RN-01: No se puede activar una BOM sin al menos un componente
    IF NEW.estado = 'ACTIVO' THEN
        IF NOT EXISTS (SELECT 1 FROM bom_detalle WHERE bom_id = NEW.bom_id) THEN
            RAISE EXCEPTION 'Error RN-01: No es posible activar la BOM % sin al menos un componente registrado en bom_detalle.', NEW.bom_id;
        END IF;
    END IF;

    NEW.version_concurrencia := OLD.version_concurrencia + 1;
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_transicion_estado_bom ON bom_cabecera;
CREATE TRIGGER trg_check_transicion_estado_bom
BEFORE UPDATE OF estado ON bom_cabecera
FOR EACH ROW EXECUTE FUNCTION trg_validar_transicion_estados_bom();

-- 4.3 Validación de líneas de detalle, inmutabilidad y reglas de dominio (Issue 1 + Issue 2)
CREATE OR REPLACE FUNCTION trg_validar_detalle_bom()
RETURNS TRIGGER AS $$
DECLARE
    v_bom_id BIGINT;
    v_parent_sku VARCHAR(50);
    v_estado VARCHAR(15);
    v_uom_base_comp VARCHAR(10);
BEGIN
    v_bom_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.bom_id ELSE NEW.bom_id END;

    SELECT parent_sku, estado
    INTO v_parent_sku, v_estado
    FROM bom_cabecera
    WHERE bom_id = v_bom_id;

    -- RN-14: Solo se permiten cambios sobre líneas cuya cabecera esté en BORRADOR
    IF v_estado <> 'BORRADOR' THEN
        RAISE EXCEPTION 'Error RN-14: La BOM % se encuentra en estado % (inmutable). Clone a una nueva versión BORRADOR para modificar componentes.',
            v_bom_id, v_estado;
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    -- Prevención básica de autoreferencia directa (el grafo multinivel DAG se complementa en Issue 3)
    IF v_parent_sku = NEW.component_sku THEN
        RAISE EXCEPTION 'Error RN-13: Autoreferencia directa prohibida. El artículo % no puede ser componente de sí mismo.', NEW.component_sku;
    END IF;

    -- Delega validación de existencia, estado activo, cantidad > 0 y discreción al Issue 1
    PERFORM fn_validar_cantidad_articulo(NEW.component_sku, NEW.cantidad);

    -- Delega validación de compatibilidad dimensional / conversión UOM al Issue 1
    SELECT uom_base_id INTO v_uom_base_comp
    FROM articulos
    WHERE sku = NEW.component_sku;

    PERFORM fn_convertir_uom(NEW.cantidad, NEW.uom_id, v_uom_base_comp, NEW.component_sku);

    IF TG_OP = 'UPDATE' THEN
        NEW.updated_at := CURRENT_TIMESTAMP;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_detalle_bom ON bom_detalle;
CREATE TRIGGER trg_check_detalle_bom
BEFORE INSERT OR UPDATE OR DELETE ON bom_detalle
FOR EACH ROW EXECUTE FUNCTION trg_validar_detalle_bom();

-- 5. PROCEDIMIENTOS Y FUNCIONES DE VERSIONAMIENTO Y VIGENCIA

-- 5.1 Clonación atómica de una BOM existente hacia un nuevo BORRADOR (RN06 / RN-09)
CREATE OR REPLACE FUNCTION fn_clonar_bom(
    p_bom_id_origen BIGINT,
    p_nueva_version VARCHAR(20),
    p_usuario VARCHAR(100),
    p_notas TEXT DEFAULT 'Revisión clonada a partir de versión previa'
)
RETURNS BIGINT AS $$
DECLARE
    v_nuevo_bom_id BIGINT;
    v_parent_sku VARCHAR(50);
    v_cantidad_base NUMERIC(14, 4);
    v_uom_id VARCHAR(10);
BEGIN
    SELECT parent_sku, cantidad_base, uom_id
    INTO v_parent_sku, v_cantidad_base, v_uom_id
    FROM bom_cabecera
    WHERE bom_id = p_bom_id_origen;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Error RN-09: La BOM origen con ID % no existe.', p_bom_id_origen;
    END IF;

    INSERT INTO bom_cabecera (
        parent_sku,
        version_codigo,
        cantidad_base,
        uom_id,
        estado,
        fecha_inicio,
        fecha_fin,
        notas_ingenieria,
        usuario_creacion
    ) VALUES (
        v_parent_sku,
        p_nueva_version,
        v_cantidad_base,
        v_uom_id,
        'BORRADOR',
        CURRENT_TIMESTAMP,
        NULL,
        p_notas,
        p_usuario
    )
    RETURNING bom_id INTO v_nuevo_bom_id;

    INSERT INTO bom_detalle (
        bom_id,
        component_sku,
        cantidad,
        uom_id,
        scrap_merma,
        notas_posicion
    )
    SELECT
        v_nuevo_bom_id,
        component_sku,
        cantidad,
        uom_id,
        scrap_merma,
        notas_posicion
    FROM bom_detalle
    WHERE bom_id = p_bom_id_origen;

    RETURN v_nuevo_bom_id;
END;
$$ LANGUAGE plpgsql;

-- 5.2 Selección exacta de versión vigente por fecha (soporte a BOMGraphExplosionAgent)
CREATE OR REPLACE FUNCTION fn_obtener_bom_vigente(
    p_parent_sku VARCHAR(50),
    p_fecha_demanda TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
)
RETURNS TABLE (
    bom_id BIGINT,
    parent_sku VARCHAR(50),
    version_codigo VARCHAR(20),
    cantidad_base NUMERIC(14, 4),
    uom_id VARCHAR(10),
    fecha_inicio TIMESTAMPTZ,
    fecha_fin TIMESTAMPTZ,
    total_componentes BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        c.bom_id,
        c.parent_sku,
        c.version_codigo,
        c.cantidad_base,
        c.uom_id,
        c.fecha_inicio,
        c.fecha_fin,
        COUNT(d.linea_id) AS total_componentes
    FROM bom_cabecera c
    LEFT JOIN bom_detalle d ON c.bom_id = d.bom_id
    WHERE c.parent_sku = p_parent_sku
      AND c.estado = 'ACTIVO'
      AND p_fecha_demanda >= c.fecha_inicio
      AND (c.fecha_fin IS NULL OR p_fecha_demanda < c.fecha_fin)
    GROUP BY c.bom_id;
END;
$$ LANGUAGE plpgsql;

-- 6. VISTAS DE CONSULTA PARA EL AGENTE IA Y CONTROL DE INGENIERÍA

-- Vista 1: Versiones BOM actualmente vigentes
CREATE OR REPLACE VIEW vw_bom_vigentes_actuales AS
SELECT
    c.bom_id,
    c.parent_sku,
    a.descripcion AS descripcion_padre,
    a.tipo_item,
    c.version_codigo,
    c.cantidad_base,
    c.uom_id,
    c.fecha_inicio,
    c.fecha_fin,
    COUNT(d.linea_id) AS num_componentes
FROM bom_cabecera c
JOIN articulos a ON c.parent_sku = a.sku
LEFT JOIN bom_detalle d ON c.bom_id = d.bom_id
WHERE c.estado = 'ACTIVO'
  AND CURRENT_TIMESTAMP >= c.fecha_inicio
  AND (c.fecha_fin IS NULL OR CURRENT_TIMESTAMP < c.fecha_fin)
GROUP BY c.bom_id, a.descripcion, a.tipo_item
ORDER BY c.parent_sku;

-- Vista 2: Historial completo de revisiones de ingeniería por producto
CREATE OR REPLACE VIEW vw_historial_versiones_bom AS
SELECT
    c.bom_id,
    c.parent_sku,
    a.descripcion AS descripcion_padre,
    c.version_codigo,
    c.estado,
    c.fecha_inicio,
    c.fecha_fin,
    c.usuario_creacion,
    c.usuario_aprobacion,
    c.fecha_aprobacion,
    c.version_concurrencia,
    COUNT(d.linea_id) AS total_componentes
FROM bom_cabecera c
JOIN articulos a ON c.parent_sku = a.sku
LEFT JOIN bom_detalle d ON c.bom_id = d.bom_id
GROUP BY c.bom_id, a.descripcion
ORDER BY c.parent_sku, c.created_at DESC;

-- Vista 3: Borradores pendientes de aprobación (con alerta si están vacíos)
CREATE OR REPLACE VIEW vw_borradores_pendientes_bom AS
SELECT
    c.bom_id,
    c.parent_sku,
    a.descripcion AS descripcion_padre,
    c.version_codigo,
    c.usuario_creacion,
    c.created_at,
    COUNT(d.linea_id) AS total_componentes,
    CASE
        WHEN COUNT(d.linea_id) = 0 THEN 'SIN_COMPONENTES'
        ELSE 'LISTO_PARA_APROBACION'
    END AS estado_revision
FROM bom_cabecera c
JOIN articulos a ON c.parent_sku = a.sku
LEFT JOIN bom_detalle d ON c.bom_id = d.bom_id
WHERE c.estado = 'BORRADOR'
GROUP BY c.bom_id, a.descripcion
ORDER BY c.created_at DESC;
