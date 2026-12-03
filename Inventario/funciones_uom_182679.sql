-- Modelo de Inventarios ERP - conversión de UoM y reglas de item
-- Alejandro Dominguez Castro - 182679
--
-- Idempotente: CREATE OR REPLACE / DROP TRIGGER IF EXISTS.
-- Errores    : el mensaje principal de cada RAISE es un código estable
--              (InvalidUoM, ItemNotFound, ...); el detalle va en DETAIL.

-- -----------------------------------------------------------------------------
-- 1. fn_convert_uom: conversión exacta pasando por la unidad base
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_convert_uom(
  p_item_code VARCHAR,
  p_qty       NUMERIC,
  p_from_uom  VARCHAR,
  p_to_uom    VARCHAR
) RETURNS NUMERIC(19,6)
LANGUAGE plpgsql STABLE AS $$
DECLARE
  v_group  BIGINT;
  v_from   NUMERIC;
  v_to     NUMERIC;
BEGIN
  IF p_item_code IS NULL OR p_qty IS NULL OR p_from_uom IS NULL OR p_to_uom IS NULL THEN
    RAISE EXCEPTION 'InvalidArgument'
      USING DETAIL = 'Ningún parámetro puede ser NULL.', ERRCODE = '22004';
  END IF;

  SELECT udm_id INTO v_group FROM item WHERE codigo = p_item_code;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'ItemNotFound'
      USING DETAIL = format('El artículo %L no existe.', p_item_code), ERRCODE = 'P0002';
  END IF;

  SELECT factor_a_base INTO v_from
    FROM udm_conversiones
   WHERE udm_id = v_group AND udm_codigo = upper(btrim(p_from_uom));
  IF NOT FOUND THEN
    RAISE EXCEPTION 'InvalidUoM'
      USING DETAIL = format('La unidad %L no pertenece al grupo del artículo %L.', p_from_uom, p_item_code),
            ERRCODE = '22023';
  END IF;

  SELECT factor_a_base INTO v_to
    FROM udm_conversiones
   WHERE udm_id = v_group AND udm_codigo = upper(btrim(p_to_uom));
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
-- 2. Al crear un udm, su unidad_base entra a udm_conversiones con factor 1
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trg_udm_base() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO udm_conversiones (udm_id, udm_codigo, factor_a_base)
  VALUES (NEW.udm_id, NEW.unidad_base, 1)
  ON CONFLICT (udm_id, udm_codigo) DO NOTHING;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_udm_base ON udm;
CREATE TRIGGER trg_udm_base
  AFTER INSERT ON udm
  FOR EACH ROW EXECUTE FUNCTION fn_trg_udm_base();

-- La unidad base de un grupo no se cambia (invalidaría todos los factores)
CREATE OR REPLACE FUNCTION fn_trg_udm_immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.unidad_base IS DISTINCT FROM OLD.unidad_base
     OR NEW.udm_id IS DISTINCT FROM OLD.udm_id THEN
    RAISE EXCEPTION 'BaseUoMImmutable'
      USING DETAIL = 'unidad_base y udm_id no se pueden modificar.', ERRCODE = '23000';
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_udm_immutable ON udm;
CREATE TRIGGER trg_udm_immutable
  BEFORE UPDATE ON udm
  FOR EACH ROW EXECUTE FUNCTION fn_trg_udm_immutable();

-- -----------------------------------------------------------------------------
-- 3. La fila de la unidad base siempre vale 1 y no se borra ni se renombra
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_trg_udm_conversiones_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
  v_base VARCHAR;
BEGIN
  IF TG_OP = 'DELETE' THEN
    SELECT unidad_base INTO v_base FROM udm WHERE udm_id = OLD.udm_id;
    -- Si el grupo ya no existe (borrado en cascada) se permite.
    IF FOUND AND OLD.udm_codigo = v_base THEN
      RAISE EXCEPTION 'BaseUoMProtected'
        USING DETAIL = 'No se puede eliminar la unidad base del grupo.', ERRCODE = '23000';
    END IF;
    RETURN OLD;
  END IF;

  IF TG_OP = 'UPDATE' THEN
    SELECT unidad_base INTO v_base FROM udm WHERE udm_id = OLD.udm_id;
    IF FOUND AND OLD.udm_codigo = v_base
       AND (NEW.udm_id <> OLD.udm_id OR NEW.udm_codigo <> OLD.udm_codigo) THEN
      RAISE EXCEPTION 'BaseUoMProtected'
        USING DETAIL = 'No se puede mover ni renombrar la unidad base.', ERRCODE = '23000';
    END IF;
  END IF;

  SELECT unidad_base INTO v_base FROM udm WHERE udm_id = NEW.udm_id;
  IF FOUND AND NEW.udm_codigo = v_base AND NEW.factor_a_base <> 1 THEN
    RAISE EXCEPTION 'BaseUoMFactorInvalid'
      USING DETAIL = 'El factor de la unidad base debe ser 1.', ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_udm_conversiones_guard ON udm_conversiones;
CREATE TRIGGER trg_udm_conversiones_guard
  BEFORE INSERT OR UPDATE OR DELETE ON udm_conversiones
  FOR EACH ROW EXECUTE FUNCTION fn_trg_udm_conversiones_guard();

-- -----------------------------------------------------------------------------
-- 4. ¿El artículo ya tiene movimientos?
--    Revisa, si existen, las tablas dependientes que tengan columna item_code.
--    (Tolera que el resto del schema aún no esté creado.)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_item_has_movements(p_item_code VARCHAR) RETURNS BOOLEAN
LANGUAGE plpgsql STABLE AS $$
DECLARE
  v_tbl   TEXT;
  v_found BOOLEAN;
BEGIN
  FOREACH v_tbl IN ARRAY ARRAY['inventory_doc_line', 'stock', 'lote', 'serial', 'cost_layer'] LOOP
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
      USING DETAIL = 'Los artículos no se borran; desactívelos con activo = FALSE.',
            ERRCODE = '23000';
  END IF;

  IF NEW.codigo IS DISTINCT FROM OLD.codigo THEN
    RAISE EXCEPTION 'ItemCodeImmutable'
      USING DETAIL = 'El código del artículo no se puede modificar.', ERRCODE = '23000';
  END IF;

  IF (NEW.es_por_lotes IS DISTINCT FROM OLD.es_por_lotes
      OR NEW.es_por_serie IS DISTINCT FROM OLD.es_por_serie
      OR NEW.udm_id IS DISTINCT FROM OLD.udm_id)
     AND fn_item_has_movements(OLD.codigo) THEN
    RAISE EXCEPTION 'ItemLockedByMovements'
      USING DETAIL = format('El artículo %L ya tiene movimientos: es_por_lotes, es_por_serie y udm_id no se pueden cambiar.', OLD.codigo),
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
      JOIN udm_conversiones c ON c.udm_id = i.udm_id
     WHERE i.codigo = NEW.item_code AND c.udm_codigo = NEW.uom_code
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
       FOR EACH ROW EXECUTE FUNCTION fn_trg_validate_line_uom()', p_table);
END $$;

-- Si inventory_doc_line ya existe (schema completo), se protege de inmediato.
-- Si se crea después, ejecutar: SELECT fn_attach_uom_guard('inventory_doc_line');
DO $$ BEGIN
  IF to_regclass('inventory_doc_line') IS NOT NULL THEN
    PERFORM fn_attach_uom_guard('inventory_doc_line');
  END IF;
END $$;