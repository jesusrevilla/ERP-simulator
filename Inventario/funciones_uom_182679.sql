-- =============================================================================
-- MÓDULO DE INVENTARIO ERP - Conversión de UoM y reglas del maestro de artículos
-- Autor : Alejandro Domínguez Castro - 182679
--
-- Idempotente: CREATE OR REPLACE / DROP TRIGGER IF EXISTS.
-- Errores    : el mensaje principal de cada RAISE es un código estable
--              (InvalidUoM, ItemNotFound, ...); el detalle va en DETAIL.
--
-- Integración final: adaptado a uom_group / uom_conversion / item(item_code)
-- y corregido el marcador @@LINE_UOM@@ que impedía crear fn_trg_validate_line_uom.
-- =============================================================================
SET search_path = erp, public;

-- -----------------------------------------------------------------------------
-- 1. fn_convert_uom: conversión exacta pasando por la unidad base (PU03)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_convert_uom(
  p_item_code VARCHAR,
  p_qty       NUMERIC,
  p_from_uom  VARCHAR,
  p_to_uom    VARCHAR
) RETURNS NUMERIC(19,6)
LANGUAGE plpgsql STABLE AS $$
DECLARE
  v_group  INT;
  v_from   NUMERIC;
  v_to     NUMERIC;
BEGIN
  IF p_item_code IS NULL OR p_qty IS NULL OR p_from_uom IS NULL OR p_to_uom IS NULL THEN
    RAISE EXCEPTION 'InvalidArgument'
      USING DETAIL = 'Ningún parámetro puede ser NULL.', ERRCODE = '22004';
  END IF;

  SELECT uom_group_id INTO v_group FROM item WHERE item_code = p_item_code;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'ItemNotFound'
      USING DETAIL = format('El artículo %L no existe.', p_item_code), ERRCODE = 'P0002';
  END IF;

  SELECT factor_to_base INTO v_from
    FROM uom_conversion
   WHERE uom_group_id = v_group AND uom_code = upper(btrim(p_from_uom));
  IF NOT FOUND THEN
    RAISE EXCEPTION 'InvalidUoM'
      USING DETAIL = format('La unidad %L no pertenece al grupo del artículo %L.', p_from_uom, p_item_code),
            ERRCODE = '22023';
  END IF;

  SELECT factor_to_base INTO v_to
    FROM uom_conversion
   WHERE uom_group_id = v_group AND uom_code = upper(btrim(p_to_uom));
  IF NOT FOUND THEN
    RAISE EXCEPTION 'InvalidUoM'
      USING DETAIL = format('La unidad %L no pertenece al grupo del artículo %L.', p_to_uom, p_item_code),
            ERRCODE = '22023';
  END IF;

  -- Todo en NUMERIC: primero multiplica y luego divide (menos error); redondea a 6 decimales.
  RETURN round(p_qty * v_from / v_to, 6);
END $$;

COMMENT ON FUNCTION fn_convert_uom(VARCHAR, NUMERIC, VARCHAR, VARCHAR) IS
  'Convierte p_qty de p_from_uom a p_to_uom usando el grupo de UoM del artículo. InvalidUoM si la unidad es ajena.';

-- -----------------------------------------------------------------------------
-- 2. Al crear un grupo, su base_uom entra a uom_conversion con factor 1
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trg_uom_group_base() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO uom_conversion (uom_group_id, uom_code, factor_to_base)
  VALUES (NEW.uom_group_id, NEW.base_uom, 1)
  ON CONFLICT (uom_group_id, uom_code) DO NOTHING;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_uom_group_base ON uom_group;
CREATE TRIGGER trg_uom_group_base
  AFTER INSERT ON uom_group
  FOR EACH ROW EXECUTE FUNCTION fn_trg_uom_group_base();

-- La unidad base de un grupo no se cambia
CREATE OR REPLACE FUNCTION fn_trg_uom_group_immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.base_uom IS DISTINCT FROM OLD.base_uom
     OR NEW.uom_group_id IS DISTINCT FROM OLD.uom_group_id THEN
    RAISE EXCEPTION 'BaseUoMImmutable'
      USING DETAIL = 'base_uom y uom_group_id no se pueden modificar.', ERRCODE = '23000';
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_uom_group_immutable ON uom_group;
CREATE TRIGGER trg_uom_group_immutable
  BEFORE UPDATE ON uom_group
  FOR EACH ROW EXECUTE FUNCTION fn_trg_uom_group_immutable();

-- -----------------------------------------------------------------------------
-- 3. La fila de la unidad base siempre vale 1 y no se borra ni se renombra
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trg_uom_conversion_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
  v_base VARCHAR;
BEGIN
  IF TG_OP = 'DELETE' THEN
    SELECT base_uom INTO v_base FROM uom_group WHERE uom_group_id = OLD.uom_group_id;
    IF FOUND AND OLD.uom_code = v_base THEN
      RAISE EXCEPTION 'BaseUoMProtected'
        USING DETAIL = 'No se puede eliminar la unidad base del grupo.', ERRCODE = '23000';
    END IF;
    RETURN OLD;
  END IF;

  IF TG_OP = 'UPDATE' THEN
    SELECT base_uom INTO v_base FROM uom_group WHERE uom_group_id = OLD.uom_group_id;
    IF FOUND AND OLD.uom_code = v_base
       AND (NEW.uom_group_id <> OLD.uom_group_id OR NEW.uom_code <> OLD.uom_code) THEN
      RAISE EXCEPTION 'BaseUoMProtected'
        USING DETAIL = 'No se puede mover ni renombrar la unidad base.', ERRCODE = '23000';
    END IF;
  END IF;

  SELECT base_uom INTO v_base FROM uom_group WHERE uom_group_id = NEW.uom_group_id;
  IF FOUND AND NEW.uom_code = v_base AND NEW.factor_to_base <> 1 THEN
    RAISE EXCEPTION 'BaseUoMFactorInvalid'
      USING DETAIL = 'El factor de la unidad base debe ser 1.', ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_uom_conversion_guard ON uom_conversion;
CREATE TRIGGER trg_uom_conversion_guard
  BEFORE INSERT OR UPDATE OR DELETE ON uom_conversion
  FOR EACH ROW EXECUTE FUNCTION fn_trg_uom_conversion_guard();

-- -----------------------------------------------------------------------------
-- 4. ¿El artículo ya tiene movimientos? Revisa, si existen, las tablas
--    dependientes con columna item_code (tolera que aún no estén creadas).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_item_has_movements(p_item_code VARCHAR) RETURNS BOOLEAN
LANGUAGE plpgsql STABLE AS $$
DECLARE
  v_tbl   TEXT;
  v_found BOOLEAN;
BEGIN
  FOREACH v_tbl IN ARRAY ARRAY['erp.inventory_doc_line', 'erp.item_stock', 'erp.batch',
                               'erp.serial_number', 'erp.cost_layer'] LOOP
    IF to_regclass(v_tbl) IS NOT NULL
       AND EXISTS (SELECT 1 FROM pg_attribute
                    WHERE attrelid = to_regclass(v_tbl)
                      AND attname = 'item_code' AND NOT attisdropped) THEN
      EXECUTE format('SELECT EXISTS (SELECT 1 FROM %s WHERE item_code = $1)', to_regclass(v_tbl))
        INTO v_found USING p_item_code;
      IF v_found THEN RETURN TRUE; END IF;
    END IF;
  END LOOP;
  RETURN FALSE;
END $$;

-- -----------------------------------------------------------------------------
-- 5. Bloqueo de cambios en item con movimientos + los artículos no se borran
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trg_item_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'ItemNotDeletable'
      USING DETAIL = 'Los artículos no se borran; desactívelos con active = FALSE.',
            ERRCODE = '23000';
  END IF;

  IF NEW.item_code IS DISTINCT FROM OLD.item_code THEN
    RAISE EXCEPTION 'ItemCodeImmutable'
      USING DETAIL = 'El código del artículo no se puede modificar.', ERRCODE = '23000';
  END IF;

  IF (NEW.batch_managed IS DISTINCT FROM OLD.batch_managed
      OR NEW.serial_managed IS DISTINCT FROM OLD.serial_managed
      OR NEW.uom_group_id IS DISTINCT FROM OLD.uom_group_id)
     AND fn_item_has_movements(OLD.item_code) THEN
    RAISE EXCEPTION 'ItemLockedByMovements'
      USING DETAIL = format('El artículo %L ya tiene movimientos: batch_managed, serial_managed y uom_group_id no se pueden cambiar.', OLD.item_code),
            ERRCODE = '23000';
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_item_guard ON item;
CREATE TRIGGER trg_item_guard
  BEFORE UPDATE OR DELETE ON item
  FOR EACH ROW EXECUTE FUNCTION fn_trg_item_guard();

-- -----------------------------------------------------------------------------
-- 6. Validación de uom_code contra el grupo del artículo (inventory_doc_line)
--    Se usa trigger y no FK compuesta porque la línea no almacena el grupo.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trg_validate_line_uom() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
      FROM item i
      JOIN uom_conversion c ON c.uom_group_id = i.uom_group_id
     WHERE i.item_code = NEW.item_code AND c.uom_code = NEW.uom_code
  ) THEN
    RAISE EXCEPTION 'InvalidUoM'
      USING DETAIL = format('La unidad %L no pertenece al grupo del artículo %L.', NEW.uom_code, NEW.item_code),
            ERRCODE = '22023';
  END IF;
  RETURN NEW;
END $$;

-- Engancha la validación a cualquier tabla con columnas (item_code, uom_code)
CREATE OR REPLACE FUNCTION fn_attach_uom_guard(p_table regclass) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT count(*) FROM pg_attribute
       WHERE attrelid = p_table AND attname IN ('item_code', 'uom_code') AND NOT attisdropped) <> 2 THEN
    RAISE EXCEPTION 'TableMissingColumns'
      USING DETAIL = format('La tabla %s debe tener columnas item_code y uom_code.', p_table);
  END IF;
  EXECUTE format('DROP TRIGGER IF EXISTS trg_validate_line_uom ON %s', p_table);
  EXECUTE format(
    'CREATE TRIGGER trg_validate_line_uom BEFORE INSERT OR UPDATE OF item_code, uom_code ON %s
       FOR EACH ROW EXECUTE FUNCTION erp.fn_trg_validate_line_uom()', p_table);
END $$;

-- Si inventory_doc_line ya existe se protege de inmediato; si no, 00_run_all.sql
-- ejecuta SELECT erp.fn_attach_uom_guard('erp.inventory_doc_line') al crearla.
DO $$ BEGIN
  IF to_regclass('erp.inventory_doc_line') IS NOT NULL THEN
    PERFORM fn_attach_uom_guard('erp.inventory_doc_line');
  END IF;
END $$;
