-- =====================================================================
-- MÓDULO DE INVENTARIO ERP - Secciones 3 y 4 del esquema `erp`
-- Autor: 178823
-- Componente: Almacenes, ubicaciones, lotes y series (trazabilidad)
-- Requiere: secciones 0-2 (tipos ENUM e `item`, 182679)
-- =====================================================================
SET search_path = erp, public;

-- ---------------------------------------------------------------------
-- 3. ALMACENES Y UBICACIONES
-- ---------------------------------------------------------------------
-- type: NORMAL | TRANSITO | RECEPCION | DROP_SHIP (virtual, sin stock físico)
CREATE TABLE IF NOT EXISTS warehouse (
    warehouse_id  SERIAL PRIMARY KEY,
    code          VARCHAR(20)  NOT NULL UNIQUE,
    name          VARCHAR(100) NOT NULL,
    type          warehouse_type NOT NULL DEFAULT 'NORMAL',
    active        BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS bin_location (
    bin_id        SERIAL PRIMARY KEY,
    warehouse_id  INT NOT NULL REFERENCES warehouse(warehouse_id),
    code          VARCHAR(30) NOT NULL,
    UNIQUE (warehouse_id, code),
    -- permite FK compuestas (bin_id, warehouse_id): la ubicación debe ser del mismo almacén
    UNIQUE (bin_id, warehouse_id)
);

-- ---------------------------------------------------------------------
-- 4. LOTES Y SERIES
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS batch (
    batch_id          BIGSERIAL PRIMARY KEY,
    item_code         VARCHAR(50) NOT NULL REFERENCES item(item_code),
    batch_number      VARCHAR(50) NOT NULL,
    manufacture_date  DATE,
    expiry_date       DATE NOT NULL,                     -- RN02: caducidad obligatoria
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (item_code, batch_number),
    UNIQUE (batch_id, item_code),                        -- para FK compuesta lote-artículo
    CONSTRAINT ck_batch_dates CHECK (manufacture_date IS NULL OR expiry_date >= manufacture_date)
);
CREATE INDEX IF NOT EXISTS ix_batch_expiry ON batch (expiry_date);

-- status: EN_STOCK (tiene almacén) | VENDIDO | EN_TRANSITO (sin almacén)
CREATE TABLE IF NOT EXISTS serial_number (
    serial_id     BIGSERIAL PRIMARY KEY,
    item_code     VARCHAR(50) NOT NULL REFERENCES item(item_code),
    serial        VARCHAR(80) NOT NULL,
    status        serial_status NOT NULL DEFAULT 'EN_STOCK',
    warehouse_id  INT REFERENCES warehouse(warehouse_id),
    bin_id        INT,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (item_code, serial),
    CONSTRAINT fk_serial_bin FOREIGN KEY (bin_id, warehouse_id)
        REFERENCES bin_location (bin_id, warehouse_id),
    -- una serie en stock siempre sabe dónde está; vendida o en tránsito no tiene almacén
    CONSTRAINT ck_serial_location CHECK ((status = 'EN_STOCK') = (warehouse_id IS NOT NULL)),
    CONSTRAINT ck_serial_bin CHECK (bin_id IS NULL OR warehouse_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_serial_status ON serial_number (item_code, status);
