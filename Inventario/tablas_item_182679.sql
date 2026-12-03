--- PROPUESTA DE LA TABLA ITEM
--- Autor: Alejandro Dominguez 182679
--- Se incluyen otras tablas necesarias para la creacion de la tabla ITEMS

-- Integración final: nombres alineados al esquema canónico del equipo
-- (item_code, uom_group, uom_conversion, valores de ENUM) porque así los usan
-- las secciones 3-9, sp_post_inventory_movement (182134) y la valuación (181884).

--------> Para cumplir el requerimiento de valuacion de costos de inventario,
--        implemento un enum con los metodos contables automatizados
DO $$ BEGIN
  CREATE TYPE metodo_contable AS ENUM ('FIFO','PROMEDIO_MOVIL','ESTANDAR');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- Resto de ENUM compartidos del módulo (nombres según el plan de trabajo)
DO $$ BEGIN
  CREATE TYPE warehouse_type AS ENUM ('FISICO', 'TRANSITO', 'RECEPCION', 'DROP_SHIP');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE inv_doc_type AS ENUM ('ENTRADA', 'SALIDA', 'TRASPASO', 'AJUSTE', 'DEVOLUCION', 'REVERSION');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE inv_doc_status AS ENUM ('CONTABILIZADO', 'CANCELADO');   -- RN03: inmutables, solo se cancelan por reversión
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE order_status AS ENUM ('ABIERTO', 'PARCIAL', 'CERRADO', 'CANCELADO');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE serial_status AS ENUM ('DISPONIBLE', 'EN_TRANSITO', 'VENDIDO', 'DEVUELTO', 'BAJA');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

--- Unidades de medida (piezas, metros, etc...)
CREATE TABLE IF NOT EXISTS udm (
    udm_id      SERIAL PRIMARY KEY,
    name        VARCHAR(80) NOT NULL UNIQUE,
    unidad_base VARCHAR(20) NOT NULL,           -- unidad base del grupo (PZA,M,etc...)
    CONSTRAINT chk_udm_unidad_base_fmt CHECK (unidad_base <> '' AND unidad_base = upper(btrim(unidad_base)))
);

--- Se guarda la equivalencia (1 CAJA = factor_a_base unidades base)
CREATE TABLE IF NOT EXISTS udm_conversiones (
    udm_id          INT NOT NULL REFERENCES udm(udm_id),
    udm_codigo      VARCHAR(20) NOT NULL UNIQUE,
    factor_a_base   NUMERIC(19,6) NOT NULL CHECK (factor_a_base > 0), --- nFactor
    PRIMARY KEY     (udm_id, udm_codigo),
    CONSTRAINT chk_udm_codigo_fmt CHECK (udm_codigo <> '' AND udm_codigo = upper(btrim(udm_codigo)))
);

-- Liga udm.unidad_base con udm_conversiones (en el original no existía).
-- DEFERRABLE INITIALLY DEFERRED: el trigger AFTER INSERT inserta la fila base
-- (ver funciones_udm_182679.sql) y la FK se valida al COMMIT.
DO $$ BEGIN
  ALTER TABLE udm
    ADD CONSTRAINT fk_udm_unidad_base
    FOREIGN KEY (udm_id, unidad_base)
    REFERENCES udm_conversiones (udm_id, udm_codigo)
    DEFERRABLE INITIALLY DEFERRED;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS item(
    codigo          VARCHAR(50) PRIMARY KEY,
    descripcion     VARCHAR(255) NOT NULL,
    --> Cumpliendo el req de definir comportamiento
    es_de_venta     BOOLEAN NOT NULL DEFAULT TRUE,
    es_de_compra    BOOLEAN NOT NULL DEFAULT TRUE,
    es_inventario   BOOLEAN NOT NULL DEFAULT TRUE,
    --> Cumpliendo el req de trazabilidad lotes y series, en otra parte se enforzara RN02 pero aqui se deja la base
    es_por_lotes    BOOLEAN NOT NULL DEFAULT FALSE,
    es_por_serie    BOOLEAN NOT NULL DEFAULT FALSE,
    --> Se continua con el req de valuacion
    metodo_contable metodo_contable NOT NULL DEFAULT 'ESTANDAR', -- Por defecto se marca estandar
    costo_estandar  NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (costo_estandar >= 0),
    costo_promedio  NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (costo_promedio >= 0),
    udm_id          INT NOT NULL REFERENCES udm(udm_id),
    activo          BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en       TIMESTAMP NOT NULL DEFAULT now(),

    -- Si un item no es de inventario interno, no puede gestionarse por lote o serie
    CONSTRAINT chk_item_tracking CHECK (es_inventario OR NOT (es_por_lotes OR es_por_serie)),
    CONSTRAINT chk_item_no_es_ambos CHECK (NOT (es_por_lotes AND es_por_serie))
);

CREATE INDEX IF NOT EXISTS idx_item_udm    ON item (udm_id);
CREATE INDEX IF NOT EXISTS idx_item_activo ON item (activo) WHERE activo;

COMMENT ON TABLE  udm                      IS 'Grupo de unidades de medida con una unidad base.';
COMMENT ON TABLE  udm_conversiones         IS 'Unidades del grupo y su factor hacia la unidad base.';
COMMENT ON COLUMN udm_conversiones.factor_a_base IS 'Unidades base que equivalen a 1 udm_codigo. NUMERIC exacto.';
COMMENT ON TABLE  item                     IS 'Maestro de artículos. Fuente única para todas las tablas del módulo (ID01).';