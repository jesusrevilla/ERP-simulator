-- =============================================================================
-- MÓDULO DE INVENTARIO ERP - Secciones 0, 1 y 2 del esquema `erp`
-- Autor     : Alejandro Domínguez Castro - 182679
-- Contenido : 0) ENUMs compartidos por todo el módulo
--             1) Grupos de unidades de medida (uom_group, uom_conversion)
--             2) Maestro de artículos (item)
-- Idempotente: se puede ejecutar varias veces sin error.
-- Las funciones y triggers (fn_convert_uom, etc.) viven en funciones_uom_182679.sql
--
-- Integración final: nombres alineados al esquema canónico del equipo
-- (item_code, uom_group, uom_conversion, valores de ENUM) porque así los usan
-- las secciones 3-9, sp_post_inventory_movement (182134) y la valuación (181884).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS erp;
SET search_path = erp, public;

-- -----------------------------------------------------------------------------
-- SECCIÓN 0. TIPOS ENUMERADOS COMPARTIDOS
-- -----------------------------------------------------------------------------
-- Métodos contables de valuación (requerimiento "Valuación de Costos")
DO $$ BEGIN
  CREATE TYPE costing_method AS ENUM ('FIFO', 'PROMEDIO_MOVIL', 'ESTANDAR');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- NORMAL | TRANSITO | RECEPCION | DROP_SHIP (virtual, sin stock físico)
DO $$ BEGIN
  CREATE TYPE warehouse_type AS ENUM ('NORMAL', 'TRANSITO', 'RECEPCION', 'DROP_SHIP');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE inv_doc_type AS ENUM ('ENTRADA', 'SALIDA', 'DEVOLUCION_ENTRADA',
                                    'DEVOLUCION_SALIDA', 'TRANSFERENCIA', 'REVERSION');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- RN03: los documentos son inmutables, solo pasan a CANCELADO por reversión
DO $$ BEGIN
  CREATE TYPE inv_doc_status AS ENUM ('PUBLICADO', 'CANCELADO');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE order_status AS ENUM ('ABIERTA', 'CERRADA', 'CANCELADA');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE serial_status AS ENUM ('EN_STOCK', 'VENDIDO', 'EN_TRANSITO');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- -----------------------------------------------------------------------------
-- SECCIÓN 1. GRUPOS DE UNIDADES DE MEDIDA
-- -----------------------------------------------------------------------------
-- Grupo (piezas, peso, etc.) con su unidad base
CREATE TABLE IF NOT EXISTS uom_group (
    uom_group_id  SERIAL PRIMARY KEY,
    name          VARCHAR(80) NOT NULL UNIQUE,
    base_uom      VARCHAR(20) NOT NULL,             -- unidad base del grupo (PZA, KG, ...)
    CONSTRAINT chk_uom_group_base_fmt CHECK (base_uom <> '' AND base_uom = upper(btrim(base_uom)))
);

-- Equivalencia de cada unidad del grupo: 1 uom_code = factor_to_base unidades base.
-- La PK es compuesta: la misma unidad (p. ej. CAJA) puede tener factores distintos
-- en grupos distintos (caja de 50 vs. caja de 12).
CREATE TABLE IF NOT EXISTS uom_conversion (
    uom_group_id   INT NOT NULL REFERENCES uom_group(uom_group_id),
    uom_code       VARCHAR(20) NOT NULL,
    factor_to_base NUMERIC(19,6) NOT NULL CHECK (factor_to_base > 0),   -- Caja = 50
    PRIMARY KEY (uom_group_id, uom_code),
    CONSTRAINT chk_uom_code_fmt CHECK (uom_code <> '' AND uom_code = upper(btrim(uom_code)))
);

-- La unidad base del grupo debe existir en uom_conversion. DEFERRABLE: el trigger
-- AFTER INSERT (funciones_uom_182679.sql) inserta la fila base y la FK se valida al COMMIT.
DO $$ BEGIN
  ALTER TABLE uom_group
    ADD CONSTRAINT fk_uom_group_base
    FOREIGN KEY (uom_group_id, base_uom)
    REFERENCES uom_conversion (uom_group_id, uom_code)
    DEFERRABLE INITIALLY DEFERRED;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- -----------------------------------------------------------------------------
-- SECCIÓN 2. MAESTRO DE ARTÍCULOS
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS item (
    item_code         VARCHAR(50)  PRIMARY KEY,
    description       VARCHAR(255) NOT NULL,
    -- comportamiento del artículo (requerimiento "Gestión de Datos Maestros")
    is_sales_item     BOOLEAN NOT NULL DEFAULT TRUE,
    is_purchase_item  BOOLEAN NOT NULL DEFAULT TRUE,
    is_inventory_item BOOLEAN NOT NULL DEFAULT TRUE,
    -- base de trazabilidad (RN02 se aplica en traceability_triggers_178823.sql)
    batch_managed     BOOLEAN NOT NULL DEFAULT FALSE,
    serial_managed    BOOLEAN NOT NULL DEFAULT FALSE,
    -- valuación
    costing_method    costing_method NOT NULL DEFAULT 'PROMEDIO_MOVIL',
    standard_cost     NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (standard_cost >= 0),
    avg_cost          NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (avg_cost >= 0),
    uom_group_id      INT NOT NULL REFERENCES uom_group(uom_group_id),
    active            BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- un artículo que no es de inventario no puede gestionarse por lote o serie
    CONSTRAINT ck_item_tracking CHECK (is_inventory_item OR NOT (batch_managed OR serial_managed)),
    CONSTRAINT ck_item_not_both CHECK (NOT (batch_managed AND serial_managed))
);

CREATE INDEX IF NOT EXISTS ix_item_uom_group ON item (uom_group_id);
CREATE INDEX IF NOT EXISTS ix_item_active    ON item (active) WHERE active;

COMMENT ON TABLE  uom_group                     IS 'Grupo de unidades de medida con una unidad base.';
COMMENT ON TABLE  uom_conversion                IS 'Unidades del grupo y su factor hacia la unidad base.';
COMMENT ON COLUMN uom_conversion.factor_to_base IS 'Unidades base que equivalen a 1 uom_code. NUMERIC exacto.';
COMMENT ON TABLE  item                          IS 'Maestro de artículos. Fuente única para todas las tablas del módulo (ID01).';
