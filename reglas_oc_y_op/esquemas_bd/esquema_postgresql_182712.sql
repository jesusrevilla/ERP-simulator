-- ============================================================================
-- Esquema Relacional PostgreSQL (Propuesta Aditiva) — Módulo OC y OP (182712)
-- Alumno: Rafael Sánchez Saucedo (Matrícula 182712)
-- Issue: #229 — Reglas de Órdenes de Compra y Órdenes de Producción
-- Compatibilidad: Extiende sql/init.sql (products, materials, inventory,
--                 bill_of_materials, sales_orders) sin modificar tablas base.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Catálogo auxiliar de proveedores (soporte a llave foránea en OC)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS proveedores (
    id_proveedor SERIAL PRIMARY KEY,
    codigo_proveedor VARCHAR(30) UNIQUE NOT NULL,
    razon_social VARCHAR(150) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 2. Órdenes de Compra (OC) y Detalle con Inspección de Calidad y ±5%
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ordenes_compra (
    id_oc SERIAL PRIMARY KEY,
    folio_oc VARCHAR(40) UNIQUE NOT NULL,
    id_proveedor INTEGER NOT NULL REFERENCES proveedores(id_proveedor),
    incoterm VARCHAR(20) NOT NULL DEFAULT 'DAP',
    fecha_emision DATE NOT NULL DEFAULT CURRENT_DATE,
    fecha_entrega_prometida DATE NOT NULL,
    estado VARCHAR(30) NOT NULL DEFAULT 'Emitida',
    autorizacion_gerencial BOOLEAN NOT NULL DEFAULT FALSE,
    autorizado_por VARCHAR(100),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- EVT-INT-004: Consistencia de fechas operativas
    CONSTRAINT chk_oc_fechas CHECK (fecha_entrega_prometida >= fecha_emision),
    -- EVT-INT-003: Valores lógicos y estados oficiales (Enum)
    CONSTRAINT chk_oc_estado CHECK (
        estado IN (
            'Emitida',
            'En Aduana/Tránsito',
            'Inspección de Calidad',
            'Cerrada Conforme',
            'Cerrada con Discrepancia',
            'Devuelta'
        )
    )
);

CREATE TABLE IF NOT EXISTS ordenes_compra_detalle (
    id_detalle SERIAL PRIMARY KEY,
    id_oc INTEGER NOT NULL REFERENCES ordenes_compra(id_oc),
    material_id INTEGER NOT NULL REFERENCES materials(id),
    lote_proveedor VARCHAR(60),
    cantidad_solicitada INTEGER NOT NULL,
    cantidad_recibida INTEGER NOT NULL DEFAULT 0,
    cantidad_aceptada INTEGER NOT NULL DEFAULT 0,
    cantidad_rechazada INTEGER NOT NULL DEFAULT 0,
    precio_unitario NUMERIC(12, 4) NOT NULL,
    tolerancia_pct NUMERIC(5, 2) NOT NULL DEFAULT 5.00,
    folio_devolucion VARCHAR(50),

    -- EVT-INT-001: Restricciones de dominio positivas y cuadre de QA
    CONSTRAINT chk_ocd_solicitada CHECK (cantidad_solicitada > 0),
    CONSTRAINT chk_ocd_recibida CHECK (cantidad_recibida >= 0),
    CONSTRAINT chk_ocd_aceptada CHECK (cantidad_aceptada >= 0),
    CONSTRAINT chk_ocd_rechazada CHECK (cantidad_rechazada >= 0),
    CONSTRAINT chk_ocd_precio CHECK (precio_unitario >= 0),
    CONSTRAINT chk_ocd_tolerancia CHECK (tolerancia_pct >= 0 AND tolerancia_pct <= 100),
    CONSTRAINT chk_ocd_cuadre_qa CHECK (cantidad_aceptada + cantidad_rechazada <= cantidad_recibida)
);

-- ----------------------------------------------------------------------------
-- 3. Lotes de Inventario (Cuarentena aislada del MRP + Control FEFO)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS lotes_inventario (
    id_lote SERIAL PRIMARY KEY,
    codigo_lote VARCHAR(60) UNIQUE NOT NULL,
    material_id INTEGER NOT NULL REFERENCES materials(id),
    id_oc INTEGER REFERENCES ordenes_compra(id_oc),
    ubicacion_almacen VARCHAR(40) NOT NULL DEFAULT 'Inspección/Calidad',
    estado_lote VARCHAR(30) NOT NULL DEFAULT 'En Cuarentena',
    stock_fisico INTEGER NOT NULL DEFAULT 0,
    stock_reservado INTEGER NOT NULL DEFAULT 0,
    stock_en_transito INTEGER NOT NULL DEFAULT 0,
    stock_minimo INTEGER NOT NULL DEFAULT 0,
    stock_maximo INTEGER NOT NULL DEFAULT 0,
    punto_reorden INTEGER NOT NULL DEFAULT 0,
    costo_unitario_real NUMERIC(12, 4) NOT NULL DEFAULT 0,
    fecha_fabricacion DATE NOT NULL,
    fecha_recepcion DATE NOT NULL DEFAULT CURRENT_DATE,
    fecha_caducidad DATE NOT NULL,
    solo_lectura BOOLEAN NOT NULL DEFAULT FALSE,

    -- EVT-INT-006: Prevención estricta de stock negativo y sobre-reserva
    CONSTRAINT chk_lote_stock_fisico CHECK (stock_fisico >= 0),
    CONSTRAINT chk_lote_stock_reservado CHECK (stock_reservado >= 0 AND stock_reservado <= stock_fisico),
    CONSTRAINT chk_lote_stock_transito CHECK (stock_en_transito >= 0),
    CONSTRAINT chk_lote_limites CHECK (stock_minimo >= 0 AND punto_reorden >= 0 AND stock_maximo >= 0),
    CONSTRAINT chk_lote_costo CHECK (costo_unitario_real >= 0),
    -- EVT-INT-004: Caducidad estrictamente posterior a fabricación y recepción
    CONSTRAINT chk_lote_fechas CHECK (fecha_caducidad > fecha_fabricacion AND fecha_caducidad > fecha_recepcion),
    CONSTRAINT chk_lote_estado CHECK (
        estado_lote IN (
            'En Cuarentena',
            'Disponible',
            'Reservado',
            'Agotado',
            'Bloqueado/Vencido',
            'Cerrado'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_lotes_fefo
    ON lotes_inventario (material_id, ubicacion_almacen, estado_lote, fecha_caducidad ASC);

-- ----------------------------------------------------------------------------
-- 4. Órdenes de Producción (OP) con Merma, Balance de Masa y Desvío ±3%
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ordenes_produccion (
    id_op SERIAL PRIMARY KEY,
    folio_op VARCHAR(40) UNIQUE NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id),
    sales_order_id INTEGER REFERENCES sales_orders(id),
    lote_producto_terminado VARCHAR(60) UNIQUE,
    cantidad_programada INTEGER NOT NULL,
    merma_nominal_pct NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    cantidad_real_producida INTEGER NOT NULL DEFAULT 0,
    scrap_real INTEGER NOT NULL DEFAULT 0,
    centro_trabajo VARCHAR(60) NOT NULL DEFAULT 'Linea_Ensamble_PC_Gamer',
    estado VARCHAR(30) NOT NULL DEFAULT 'Liberada',
    justificacion_desvio TEXT,
    supervisor_responsable VARCHAR(100),
    fecha_inicio TIMESTAMP,
    fecha_cierre TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- EVT-INT-001: Dominios válidos
    CONSTRAINT chk_op_programada CHECK (cantidad_programada > 0),
    CONSTRAINT chk_op_merma_nominal CHECK (merma_nominal_pct >= 0 AND merma_nominal_pct < 100),
    CONSTRAINT chk_op_real CHECK (cantidad_real_producida >= 0),
    CONSTRAINT chk_op_scrap CHECK (scrap_real >= 0),
    -- EVT-INT-003: Estados oficiales de OP
    CONSTRAINT chk_op_estado CHECK (
        estado IN (
            'Liberada',
            'En Preparación',
            'Paro de Línea',
            'Finalizada con Desvío',
            'Cerrada'
        )
    )
);

-- ----------------------------------------------------------------------------
-- 5. Trazabilidad Bidireccional y Consumo de Lotes por OP (Genealogía / Recall)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS op_lotes_consumidos (
    id_consumo SERIAL PRIMARY KEY,
    id_op INTEGER NOT NULL REFERENCES ordenes_produccion(id_op),
    id_lote_mp INTEGER NOT NULL REFERENCES lotes_inventario(id_lote),
    material_id INTEGER NOT NULL REFERENCES materials(id),
    lote_producto_terminado VARCHAR(60) NOT NULL,
    cantidad_reservada INTEGER NOT NULL,
    cantidad_consumida INTEGER NOT NULL DEFAULT 0,
    cantidad_scrap_lote INTEGER NOT NULL DEFAULT 0,
    es_lote_sustituto BOOLEAN NOT NULL DEFAULT FALSE,
    motivo_sustitucion TEXT,
    registrado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_oplc_reservada CHECK (cantidad_reservada > 0),
    CONSTRAINT chk_oplc_consumida CHECK (cantidad_consumida >= 0),
    CONSTRAINT chk_oplc_scrap CHECK (cantidad_scrap_lote >= 0)
);

CREATE INDEX IF NOT EXISTS idx_oplc_recall_lote_mp
    ON op_lotes_consumidos (id_lote_mp);

CREATE INDEX IF NOT EXISTS idx_oplc_op
    ON op_lotes_consumidos (id_op);

-- ----------------------------------------------------------------------------
-- 6. Triggers de Inmutabilidad (EVT-INT-009: Solo lectura en OC/OP cerradas)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_bloquear_modificacion_oc_cerrada()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.estado = 'Cerrada Conforme' THEN
        RAISE EXCEPTION 'EVT-INT-009: La OC % esta Cerrada Conforme (solo lectura). Use un movimiento de ajuste contable auditado.', OLD.folio_oc;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_inmutabilidad_oc ON ordenes_compra;
CREATE TRIGGER trg_inmutabilidad_oc
BEFORE UPDATE OR DELETE ON ordenes_compra
FOR EACH ROW
EXECUTE FUNCTION fn_bloquear_modificacion_oc_cerrada();

CREATE OR REPLACE FUNCTION fn_bloquear_modificacion_op_cerrada()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.estado = 'Cerrada' THEN
        RAISE EXCEPTION 'EVT-INT-009: La OP % esta Cerrada (solo lectura). Use un movimiento de ajuste contable auditado.', OLD.folio_op;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_inmutabilidad_op ON ordenes_produccion;
CREATE TRIGGER trg_inmutabilidad_op
BEFORE UPDATE OR DELETE ON ordenes_produccion
FOR EACH ROW
EXECUTE FUNCTION fn_bloquear_modificacion_op_cerrada();

-- ============================================================================
-- CONSULTAS CRÍTICAS REQUERIDAS POR MRP, CALIDAD, AUDITORÍA E IA (Issue #229)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Consulta 1: Stock disponible para MRP excluyendo Inspección/Calidad y vencidos
-- ----------------------------------------------------------------------------
-- SELECT
--     m.code AS codigo_material,
--     m.name AS nombre_material,
--     COALESCE(SUM(l.stock_fisico - l.stock_reservado), 0) AS stock_disponible_mrp
-- FROM materials m
-- LEFT JOIN lotes_inventario l
--     ON l.material_id = m.id
--    AND l.ubicacion_almacen <> 'Inspección/Calidad'
--    AND l.estado_lote = 'Disponible'
--    AND l.fecha_caducidad > CURRENT_DATE
-- GROUP BY m.code, m.name
-- ORDER BY m.code;

-- ----------------------------------------------------------------------------
-- Consulta 2: Selección ordenada de lotes vigentes bajo criterio FEFO
-- ----------------------------------------------------------------------------
-- SELECT
--     l.id_lote,
--     l.codigo_lote,
--     m.code AS codigo_material,
--     (l.stock_fisico - l.stock_reservado) AS disponible_lote,
--     l.fecha_caducidad,
--     (l.fecha_caducidad - CURRENT_DATE) AS dias_vida_util
-- FROM lotes_inventario l
-- JOIN materials m ON m.id = l.material_id
-- WHERE m.code = 'GPU001'
--   AND l.ubicacion_almacen <> 'Inspección/Calidad'
--   AND l.estado_lote = 'Disponible'
--   AND l.fecha_caducidad > CURRENT_DATE
--   AND (l.stock_fisico - l.stock_reservado) > 0
-- ORDER BY l.fecha_caducidad ASC, l.id_lote ASC;

-- ----------------------------------------------------------------------------
-- Consulta 3: Auditoría de balance de masa y detección de desvíos > ±3%
-- ----------------------------------------------------------------------------
-- SELECT
--     op.folio_op,
--     p.code AS producto,
--     op.cantidad_programada,
--     op.cantidad_real_producida,
--     op.scrap_real,
--     op.merma_nominal_pct,
--     ROUND(
--         ((op.scrap_real::NUMERIC / NULLIF(op.cantidad_real_producida + op.scrap_real, 0)) * 100)
--         - op.merma_nominal_pct,
--         2
--     ) AS desvio_merma_pct,
--     op.justificacion_desvio,
--     op.estado
-- FROM ordenes_produccion op
-- JOIN products p ON p.id = op.product_id
-- WHERE ABS(
--     ((op.scrap_real::NUMERIC / NULLIF(op.cantidad_real_producida + op.scrap_real, 0)) * 100)
--     - op.merma_nominal_pct
-- ) > 3.00
-- ORDER BY op.created_at DESC;

-- ----------------------------------------------------------------------------
-- Consulta 4: Genealogía inversa (Recall) por lote de materia prima (id_lote_mp)
-- ----------------------------------------------------------------------------
-- SELECT
--     l.codigo_lote AS lote_mp_defectuoso,
--     m.code AS componente,
--     op.folio_op,
--     op.lote_producto_terminado AS lote_pc001,
--     op.sales_order_id AS pedido_cliente_afectado,
--     c.cantidad_consumida,
--     c.cantidad_scrap_lote,
--     l.stock_fisico AS remanente_en_almacen
-- FROM op_lotes_consumidos c
-- JOIN lotes_inventario l ON l.id_lote = c.id_lote_mp
-- JOIN materials m ON m.id = c.material_id
-- JOIN ordenes_produccion op ON op.id_op = c.id_op
-- WHERE c.id_lote_mp = :id_lote_mp
-- ORDER BY op.folio_op;
