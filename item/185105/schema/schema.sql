-- ============================================================================
-- Proyecto Integrador ERP Inteligente - Módulo: Item Master
-- Matrícula: 185105
-- Archivo: item/185105/schema/schema.sql
-- Descripción: Definición de esquema normalizado, restricciones e índices
-- ============================================================================

-- Limpieza controlada para permitir ejecuciones reproducibles en pruebas
DROP TABLE IF EXISTS item_audit_log CASCADE;
DROP TABLE IF EXISTS items CASCADE;
DROP TABLE IF EXISTS units_of_measure CASCADE;
DROP TABLE IF EXISTS item_categories CASCADE;

-- 1. Catálogo de categorías de artículos
CREATE TABLE item_categories (
    category_id SERIAL PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL
);

-- 2. Catálogo de unidades de medida
CREATE TABLE units_of_measure (
    uom_id SERIAL PRIMARY KEY,
    uom_code VARCHAR(15) NOT NULL UNIQUE,
    description VARCHAR(80) NOT NULL
);

-- 3. Tabla maestra de artículos (Item Master)
CREATE TABLE items (
    item_id SERIAL PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    category_id INT NOT NULL,
    base_uom_id INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    standard_cost NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    reorder_level INT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_items_category
        FOREIGN KEY (category_id) REFERENCES item_categories(category_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_items_uom
        FOREIGN KEY (base_uom_id) REFERENCES units_of_measure(uom_id)
        ON DELETE RESTRICT,
    CONSTRAINT chk_items_status
        CHECK (status IN ('ACTIVE', 'INACTIVE', 'DISCONTINUED')),
    CONSTRAINT chk_items_standard_cost
        CHECK (standard_cost >= 0),
    CONSTRAINT chk_items_reorder_level
        CHECK (reorder_level >= 0)
);

-- 4. Bitácora de auditoría de cambios críticos
CREATE TABLE item_audit_log (
    audit_id SERIAL PRIMARY KEY,
    item_id INT NOT NULL,
    action_type VARCHAR(30) NOT NULL,
    old_status VARCHAR(20),
    new_status VARCHAR(20),
    old_cost NUMERIC(12, 2),
    new_cost NUMERIC(12, 2),
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_audit_item
        FOREIGN KEY (item_id) REFERENCES items(item_id)
        ON DELETE CASCADE
);

-- ============================================================================
-- Índices B-Tree para optimización de consultas frecuentes
-- Nota: items(sku) ya posee un índice B-Tree único automático por UNIQUE.
-- ============================================================================
CREATE INDEX idx_items_status_category
    ON items (status, category_id);

CREATE INDEX idx_audit_item_changed_at
    ON item_audit_log (item_id, changed_at DESC);
