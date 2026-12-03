-- =====================================================================
-- MÓDULO DE INVENTARIO ERP - Reglas de trazabilidad (RN02 y extensiones)
-- Autor: 178823
-- Requiere: secciones 0-9 del esquema `erp` y la función
--           trg_block_modification() (RN03, 182134)
--
-- Errores de negocio (ERRCODE P0001, el backend los mapea a HTTP 400):
--   InvalidBatchNumber, SerialRequired, SerialItemMismatch,
--   SerialAlreadyInStock, SerialNotAvailable, ExpiredBatch,
--   DropShipNoPhysicalStock, InvalidBinLocation, InactiveWarehouse,
--   ItemNotInventory
-- =====================================================================
SET search_path = erp, public;
SET client_min_messages = warning;   -- oculta avisos de DROP ... IF EXISTS

-- ---------------------------------------------------------------------
-- 4.1 Origen del documento: socio de negocio y orden que lo generó.
-- Permite trazar un lote hacia atrás (proveedor) y hacia adelante (cliente).
-- Es inmutable como el documento (RN03).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS inventory_doc_origin (
    doc_id        BIGINT PRIMARY KEY REFERENCES inventory_doc(doc_id),
    partner_code  VARCHAR(30) NOT NULL REFERENCES business_partner(partner_code),
    po_id         BIGINT REFERENCES purchase_order(po_id),
    so_id         BIGINT REFERENCES sales_order(so_id),
    CONSTRAINT ck_origin_one_order CHECK (po_id IS NULL OR so_id IS NULL)
);
CREATE INDEX IF NOT EXISTS ix_doc_origin_partner ON inventory_doc_origin (partner_code);

DROP TRIGGER IF EXISTS trg_origin_immutable ON inventory_doc_origin;
CREATE TRIGGER trg_origin_immutable
    BEFORE UPDATE OR DELETE ON inventory_doc_origin
    FOR EACH ROW EXECUTE FUNCTION trg_block_modification();

-- ---------------------------------------------------------------------
-- RN02: lote obligatorio y del mismo artículo (PU02)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_check_inventory_item() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_item item%ROWTYPE;
BEGIN
    SELECT * INTO v_item FROM item WHERE item_code = NEW.item_code;

    IF NOT v_item.is_inventory_item THEN
        RAISE EXCEPTION 'ItemNotInventory: el artículo % no es de inventario', NEW.item_code
              USING ERRCODE = 'P0001';
    END IF;

    IF v_item.batch_managed THEN
        IF NEW.batch_id IS NULL THEN
            RAISE EXCEPTION 'InvalidBatchNumber: lote requerido para el artículo %', NEW.item_code
                  USING ERRCODE = 'P0001';
        END IF;
        IF NOT EXISTS (SELECT 1 FROM batch b
                       WHERE b.batch_id = NEW.batch_id AND b.item_code = NEW.item_code) THEN
            RAISE EXCEPTION 'InvalidBatchNumber: el lote no existe o no corresponde al artículo %', NEW.item_code
                  USING ERRCODE = 'P0001';
        END IF;
    ELSIF NEW.batch_id IS NOT NULL THEN
        RAISE EXCEPTION 'InvalidBatchNumber: el artículo % no se gestiona por lotes', NEW.item_code
              USING ERRCODE = 'P0001';
    END IF;

    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_idl_check_item ON inventory_doc_line;
CREATE TRIGGER trg_idl_check_item
    BEFORE INSERT ON inventory_doc_line
    FOR EACH ROW EXECUTE FUNCTION trg_check_inventory_item();

-- ---------------------------------------------------------------------
-- RN02 / PF02: nº de series = |cantidad|, validado al COMMIT (diferido)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_check_serials() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_serial BOOLEAN; v_count INT;
BEGIN
    SELECT serial_managed INTO v_serial FROM item WHERE item_code = NEW.item_code;
    IF v_serial THEN
        SELECT COUNT(*) INTO v_count FROM inventory_doc_line_serial WHERE line_id = NEW.line_id;
        IF v_count <> abs(NEW.qty_base) THEN
            RAISE EXCEPTION 'SerialRequired: Asignación de serie requerida (artículo %, esperadas %, recibidas %)',
                  NEW.item_code, abs(NEW.qty_base), v_count USING ERRCODE = 'P0001';
        END IF;
    END IF;
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS trg_idl_check_serials ON inventory_doc_line;
CREATE CONSTRAINT TRIGGER trg_idl_check_serials
    AFTER INSERT ON inventory_doc_line
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION trg_check_serials();

-- ---------------------------------------------------------------------
-- Extensión: almacén activo, ubicación del mismo almacén, Drop Ship sin
-- stock físico y no surtir lotes caducados.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_check_line_location() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_wh       warehouse%ROWTYPE;
    v_doc_type inv_doc_type;
    v_expiry   DATE;
BEGIN
    SELECT * INTO v_wh FROM warehouse WHERE warehouse_id = NEW.warehouse_id;
    SELECT doc_type INTO v_doc_type FROM inventory_doc WHERE doc_id = NEW.doc_id;

    -- Una reversión debe poder deshacer cualquier movimiento ya publicado
    IF v_doc_type <> 'REVERSION' AND NOT v_wh.active THEN
        RAISE EXCEPTION 'InactiveWarehouse: el almacén % está inactivo', v_wh.code
              USING ERRCODE = 'P0001';
    END IF;

    IF v_wh.type = 'DROP_SHIP' THEN
        RAISE EXCEPTION 'DropShipNoPhysicalStock: el almacén % es virtual (envío directo) y no admite movimientos físicos', v_wh.code
              USING ERRCODE = 'P0001';
    END IF;

    IF NEW.bin_id IS NOT NULL AND NOT EXISTS (
           SELECT 1 FROM bin_location WHERE bin_id = NEW.bin_id AND warehouse_id = NEW.warehouse_id) THEN
        RAISE EXCEPTION 'InvalidBinLocation: la ubicación % no pertenece al almacén %', NEW.bin_id, v_wh.code
              USING ERRCODE = 'P0001';
    END IF;

    -- Salidas de lotes caducados: solo se permiten devoluciones a proveedor y reversiones
    IF NEW.qty_base < 0 AND NEW.batch_id IS NOT NULL
       AND v_doc_type NOT IN ('DEVOLUCION_ENTRADA', 'REVERSION') THEN
        SELECT expiry_date INTO v_expiry FROM batch WHERE batch_id = NEW.batch_id;
        IF v_expiry < CURRENT_DATE THEN
            RAISE EXCEPTION 'ExpiredBatch: el lote % caducó el %', NEW.batch_id, v_expiry
                  USING ERRCODE = 'P0001';
        END IF;
    END IF;

    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_idl_check_location ON inventory_doc_line;
CREATE TRIGGER trg_idl_check_location
    BEFORE INSERT ON inventory_doc_line
    FOR EACH ROW EXECUTE FUNCTION trg_check_line_location();

-- Drop Ship tampoco puede tener existencia cargada directamente
CREATE OR REPLACE FUNCTION trg_check_stock_warehouse() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE v_type warehouse_type; v_qty NUMERIC; v_bin INT;
BEGIN
    SELECT type INTO v_type FROM warehouse WHERE warehouse_id = NEW.warehouse_id;
    IF TG_TABLE_NAME = 'item_stock' THEN
        v_qty := NEW.on_hand; v_bin := NEW.bin_id;
    ELSE
        v_qty := NEW.qty;     v_bin := NULL;
    END IF;

    IF v_type = 'DROP_SHIP' AND v_qty > 0 THEN
        RAISE EXCEPTION 'DropShipNoPhysicalStock: un almacén de envío directo no puede tener stock físico'
              USING ERRCODE = 'P0001';
    END IF;
    IF v_bin IS NOT NULL AND NOT EXISTS (
           SELECT 1 FROM bin_location WHERE bin_id = v_bin AND warehouse_id = NEW.warehouse_id) THEN
        RAISE EXCEPTION 'InvalidBinLocation: la ubicación % no pertenece al almacén', v_bin
              USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_item_stock_wh ON item_stock;
CREATE TRIGGER trg_item_stock_wh
    BEFORE INSERT OR UPDATE ON item_stock
    FOR EACH ROW EXECUTE FUNCTION trg_check_stock_warehouse();

DROP TRIGGER IF EXISTS trg_batch_stock_wh ON batch_stock;
CREATE TRIGGER trg_batch_stock_wh
    BEFORE INSERT OR UPDATE ON batch_stock
    FOR EACH ROW EXECUTE FUNCTION trg_check_stock_warehouse();

-- Un almacén con existencia no puede convertirse en Drop Ship
CREATE OR REPLACE FUNCTION trg_check_warehouse_type() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.type = 'DROP_SHIP' AND OLD.type <> 'DROP_SHIP' AND (
           EXISTS (SELECT 1 FROM item_stock  WHERE warehouse_id = NEW.warehouse_id AND on_hand > 0) OR
           EXISTS (SELECT 1 FROM batch_stock WHERE warehouse_id = NEW.warehouse_id AND qty > 0) OR
           EXISTS (SELECT 1 FROM serial_number WHERE warehouse_id = NEW.warehouse_id)) THEN
        RAISE EXCEPTION 'DropShipNoPhysicalStock: el almacén % tiene existencias y no puede volverse Drop Ship', NEW.code
              USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_warehouse_type ON warehouse;
CREATE TRIGGER trg_warehouse_type
    BEFORE UPDATE OF type ON warehouse
    FOR EACH ROW EXECUTE FUNCTION trg_check_warehouse_type();

-- ---------------------------------------------------------------------
-- Extensión: ciclo de vida de los números de serie.
-- Se evalúa al ligar una serie con una línea de documento. Usa el último
-- movimiento previo de la serie como fuente de verdad.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_serial_movement() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_line      inventory_doc_line%ROWTYPE;
    v_doc_type  inv_doc_type;
    v_serial    serial_number%ROWTYPE;
    v_last_qty  NUMERIC;
    v_last_wh   INT;
BEGIN
    SELECT * INTO v_line FROM inventory_doc_line WHERE line_id = NEW.line_id;
    SELECT doc_type INTO v_doc_type FROM inventory_doc WHERE doc_id = v_line.doc_id;
    SELECT * INTO v_serial FROM serial_number WHERE serial_id = NEW.serial_id FOR UPDATE;

    IF v_serial.item_code <> v_line.item_code THEN
        RAISE EXCEPTION 'SerialItemMismatch: la serie % es del artículo %, no de %',
              v_serial.serial, v_serial.item_code, v_line.item_code USING ERRCODE = 'P0001';
    END IF;

    SELECT l.qty_base, l.warehouse_id INTO v_last_qty, v_last_wh
      FROM inventory_doc_line_serial s
      JOIN inventory_doc_line l ON l.line_id = s.line_id
     WHERE s.serial_id = NEW.serial_id AND s.line_id <> NEW.line_id
     ORDER BY l.line_id DESC
     LIMIT 1;

    IF v_line.qty_base > 0 THEN
        -- Entrada: la serie no puede estar ya dentro de algún almacén
        IF v_last_qty > 0 THEN
            RAISE EXCEPTION 'SerialAlreadyInStock: la serie % ya está en existencia', v_serial.serial
                  USING ERRCODE = 'P0001';
        END IF;
        UPDATE serial_number
           SET status = 'EN_STOCK', warehouse_id = v_line.warehouse_id,
               bin_id = v_line.bin_id, updated_at = now()
         WHERE serial_id = NEW.serial_id;
    ELSE
        -- Salida: la serie debe haber entrado al mismo almacén y no haber salido
        IF v_last_qty IS NULL OR v_last_qty < 0 OR v_last_wh <> v_line.warehouse_id THEN
            RAISE EXCEPTION 'SerialNotAvailable: la serie % no está disponible en el almacén de salida', v_serial.serial
                  USING ERRCODE = 'P0001';
        END IF;
        UPDATE serial_number
           SET status = CASE WHEN v_doc_type = 'TRANSFERENCIA' THEN 'EN_TRANSITO'::serial_status
                             ELSE 'VENDIDO'::serial_status END,
               warehouse_id = NULL, bin_id = NULL, updated_at = now()
         WHERE serial_id = NEW.serial_id;
    END IF;
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS trg_idls_serial_movement ON inventory_doc_line_serial;
CREATE TRIGGER trg_idls_serial_movement
    AFTER INSERT ON inventory_doc_line_serial
    FOR EACH ROW EXECUTE FUNCTION trg_serial_movement();
