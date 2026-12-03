-- Secciones 7 y 8 del esquema erp (contabilidad y documentos de inventario)
-- Incluye triggers de inmutabilidad (RN03) y validaciones diferidas (ID03)
-- Ian Cruz - 182134

CREATE SCHEMA IF NOT EXISTS erp;
SET search_path = erp, public;

-- Seccion 7: Contabilidad (ID03)

CREATE TABLE IF NOT EXISTS gl_account (
    account_code  VARCHAR(20) PRIMARY KEY,
    name          VARCHAR(120) NOT NULL
);

CREATE TABLE IF NOT EXISTS journal_entry (
    je_id         BIGSERIAL PRIMARY KEY,
    je_date       DATE NOT NULL DEFAULT CURRENT_DATE,
    memo          VARCHAR(255),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS journal_entry_line (
    je_id         BIGINT NOT NULL REFERENCES journal_entry(je_id),
    line_no       INT NOT NULL,
    account_code  VARCHAR(20) NOT NULL REFERENCES gl_account(account_code),
    debit         NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit        NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (credit >= 0),
    PRIMARY KEY (je_id, line_no),
    CHECK ((debit = 0) <> (credit = 0)) -- cada linea es o cargo o abono, no los dos
);

CREATE INDEX IF NOT EXISTS ix_jel_account ON journal_entry_line (account_code);

-- Seccion 8: Documentos de inventario (RN03)

CREATE TABLE IF NOT EXISTS inventory_doc (
    doc_id             BIGSERIAL PRIMARY KEY,
    doc_type           inv_doc_type NOT NULL,
    doc_date           DATE NOT NULL DEFAULT CURRENT_DATE,
    status             inv_doc_status NOT NULL DEFAULT 'PUBLICADO',
    reversal_of_doc_id BIGINT REFERENCES inventory_doc(doc_id),
    je_id              BIGINT NOT NULL UNIQUE REFERENCES journal_entry(je_id),
    created_by         VARCHAR(60) NOT NULL DEFAULT current_user,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_reversal CHECK ((doc_type = 'REVERSION') = (reversal_of_doc_id IS NOT NULL)),
    CONSTRAINT ck_no_self_reversal CHECK (reversal_of_doc_id IS DISTINCT FROM doc_id)
);

-- para que no se pueda revertir el mismo documento dos veces
CREATE UNIQUE INDEX IF NOT EXISTS ux_one_reversal_per_doc
    ON inventory_doc (reversal_of_doc_id) WHERE reversal_of_doc_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS inventory_doc_line (
    line_id       BIGSERIAL PRIMARY KEY,
    doc_id        BIGINT NOT NULL REFERENCES inventory_doc(doc_id),
    line_no       INT NOT NULL,
    item_code     VARCHAR(50) NOT NULL REFERENCES item(item_code),
    warehouse_id  INT NOT NULL REFERENCES warehouse(warehouse_id),
    bin_id        INT REFERENCES bin_location(bin_id),
    batch_id      BIGINT REFERENCES batch(batch_id),
    uom_code      VARCHAR(20) NOT NULL,
    qty_entered   NUMERIC(19,6) NOT NULL CHECK (qty_entered > 0),
    qty_base      NUMERIC(19,6) NOT NULL CHECK (qty_base <> 0), -- positivo entrada, negativo salida
    unit_cost     NUMERIC(19,6) NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    UNIQUE (doc_id, line_no)
);

CREATE INDEX IF NOT EXISTS ix_idl_item ON inventory_doc_line (item_code, warehouse_id);

-- series ligadas a una linea del documento
CREATE TABLE IF NOT EXISTS inventory_doc_line_serial (
    line_id       BIGINT NOT NULL REFERENCES inventory_doc_line(line_id),
    serial_id     BIGINT NOT NULL REFERENCES serial_number(serial_id),
    PRIMARY KEY (line_id, serial_id)
);

-- capas de costo para FIFO (se usa junto con la parte del integrante 5)
CREATE TABLE IF NOT EXISTS cost_layer (
    layer_id       BIGSERIAL PRIMARY KEY,
    item_code      VARCHAR(50) NOT NULL REFERENCES item(item_code),
    warehouse_id   INT NOT NULL REFERENCES warehouse(warehouse_id),
    source_line_id BIGINT NOT NULL REFERENCES inventory_doc_line(line_id),
    received_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    qty_initial    NUMERIC(19,6) NOT NULL CHECK (qty_initial > 0),
    qty_remaining  NUMERIC(19,6) NOT NULL CHECK (qty_remaining >= 0),
    unit_cost      NUMERIC(19,6) NOT NULL CHECK (unit_cost >= 0),
    CHECK (qty_remaining <= qty_initial)
);

CREATE INDEX IF NOT EXISTS ix_cost_layer_fifo
    ON cost_layer (item_code, warehouse_id, received_at) WHERE qty_remaining > 0;

-- Regla RN03: bloquear edits y deletes en documentos y asientos ya guardados

CREATE OR REPLACE FUNCTION trg_block_modification() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'ImmutableDocument: los documentos de inventario no pueden editarse ni eliminarse; use una reversión'
          USING ERRCODE = 'P0001';
END $$;

DROP TRIGGER IF EXISTS trg_idl_immutable ON inventory_doc_line;
CREATE TRIGGER trg_idl_immutable
    BEFORE UPDATE OR DELETE ON inventory_doc_line
    FOR EACH ROW EXECUTE FUNCTION trg_block_modification();

DROP TRIGGER IF EXISTS trg_idls_immutable ON inventory_doc_line_serial;
CREATE TRIGGER trg_idls_immutable
    BEFORE UPDATE OR DELETE ON inventory_doc_line_serial
    FOR EACH ROW EXECUTE FUNCTION trg_block_modification();

DROP TRIGGER IF EXISTS trg_idoc_no_delete ON inventory_doc;
CREATE TRIGGER trg_idoc_no_delete
    BEFORE DELETE ON inventory_doc
    FOR EACH ROW EXECUTE FUNCTION trg_block_modification();

-- en inventory_doc solo dejamos cambiar el status a CANCELADO si ya existe su reversion
CREATE OR REPLACE FUNCTION trg_doc_only_cancel() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'PUBLICADO' AND NEW.status = 'CANCELADO'
       AND (OLD.doc_id, OLD.doc_type, OLD.doc_date, OLD.je_id, OLD.created_at)
           IS NOT DISTINCT FROM (NEW.doc_id, NEW.doc_type, NEW.doc_date, NEW.je_id, NEW.created_at)
       AND EXISTS (SELECT 1 FROM erp.inventory_doc r
                   WHERE r.reversal_of_doc_id = OLD.doc_id AND r.doc_type = 'REVERSION') THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'ImmutableDocument: solo se permite cancelar mediante un documento de reversión'
          USING ERRCODE = 'P0001';
END $$;

DROP TRIGGER IF EXISTS trg_idoc_only_cancel ON inventory_doc;
CREATE TRIGGER trg_idoc_only_cancel
    BEFORE UPDATE ON inventory_doc
    FOR EACH ROW EXECUTE FUNCTION trg_doc_only_cancel();

-- tambien bloqueamos cambios en los asientos contables
DROP TRIGGER IF EXISTS trg_je_immutable ON journal_entry;
CREATE TRIGGER trg_je_immutable
    BEFORE UPDATE OR DELETE ON journal_entry
    FOR EACH ROW EXECUTE FUNCTION trg_block_modification();

DROP TRIGGER IF EXISTS trg_jel_immutable ON journal_entry_line;
CREATE TRIGGER trg_jel_immutable
    BEFORE UPDATE OR DELETE ON journal_entry_line
    FOR EACH ROW EXECUTE FUNCTION trg_block_modification();

-- Regla ID03: validar al commit que el asiento cuadre y que el doc tenga lineas

CREATE OR REPLACE FUNCTION trg_check_je_balanced() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_debit  NUMERIC;
    v_credit NUMERIC;
    v_je     BIGINT;
BEGIN
    v_je := COALESCE(NEW.je_id, OLD.je_id);
    SELECT COALESCE(SUM(debit), 0), COALESCE(SUM(credit), 0)
      INTO v_debit, v_credit
      FROM erp.journal_entry_line
     WHERE je_id = v_je;

    IF v_debit <> v_credit OR v_debit = 0 THEN
        RAISE EXCEPTION 'JournalEntryUnbalanced: asiento % descuadrado (D=% C=%)', v_je, v_debit, v_credit
              USING ERRCODE = 'P0001';
    END IF;
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS trg_je_balanced ON journal_entry;
CREATE CONSTRAINT TRIGGER trg_je_balanced
    AFTER INSERT ON journal_entry
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION trg_check_je_balanced();

CREATE OR REPLACE FUNCTION trg_check_doc_has_lines() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM erp.inventory_doc_line WHERE doc_id = NEW.doc_id) THEN
        RAISE EXCEPTION 'EmptyDocument: el documento % no tiene líneas', NEW.doc_id
              USING ERRCODE = 'P0001';
    END IF;
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS trg_doc_has_lines ON inventory_doc;
CREATE CONSTRAINT TRIGGER trg_doc_has_lines
    AFTER INSERT ON inventory_doc
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION trg_check_doc_has_lines();
