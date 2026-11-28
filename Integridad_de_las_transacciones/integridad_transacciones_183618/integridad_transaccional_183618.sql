-- =========================================================================
-- MOTOR DE INTEGRIDAD TRANSACCIONAL AVANZADA Y CONTROL MRP (Matrícula: 183618)
-- =========================================================================

-- 1. TABLAS BASE MRP (Con restricciones CHECK propuestas en el Punto 4)
CREATE TABLE IF NOT EXISTS inventory_mrp (
    material_id VARCHAR(20) PRIMARY KEY,
    material_name VARCHAR(100) NOT NULL,
    stock NUMERIC(12,2) NOT NULL CHECK (stock >= 0),
    reorder_point NUMERIC(12,2) NOT NULL CHECK (reorder_point >= 0)
);

CREATE TABLE IF NOT EXISTS bill_of_materials_mrp (
    bom_id SERIAL PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    material_id VARCHAR(20) NOT NULL REFERENCES inventory_mrp(material_id) ON DELETE RESTRICT,
    quantity_required NUMERIC(12,2) NOT NULL CHECK (quantity_required > 0)
);

-- 2. TABLAS DE INTEGRIDAD TRANSACCIONAL (Saga, Outbox, Idempotencia y Auditoría)
CREATE TABLE IF NOT EXISTS idempotency_keys (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    modulo VARCHAR(50) NOT NULL,
    fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS saga_transactions (
    saga_id VARCHAR(50) PRIMARY KEY,
    invoice_id VARCHAR(50) NOT NULL,
    batch_id VARCHAR(50) NOT NULL,
    monto NUMERIC(14,2) NOT NULL CHECK (monto > 0),
    fase_actual VARCHAR(40) NOT NULL CHECK (
        fase_actual IN (
            'PREPARATION', 'BATCHING', 'LOCKING', 'LOCKED',
            'EXTERNAL_DISPATCH', 'SETTLEMENT_CONFIRMED',
            'COMPLETED', 'COMPENSATED', 'FAILED'
        )
    ),
    nivel_aislamiento VARCHAR(20) NOT NULL DEFAULT 'READ_COMMITTED',
    fecha_actualizacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS outbox_events (
    outbox_message_id VARCHAR(60) PRIMARY KEY,
    saga_id VARCHAR(50) NOT NULL REFERENCES saga_transactions(saga_id) ON DELETE RESTRICT,
    event_code VARCHAR(40) NOT NULL,
    event_name VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    estatus VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE' CHECK (estatus IN ('PENDIENTE', 'PUBLICADO', 'FALLIDO')),
    fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS auditoria_transacciones (
    audit_id SERIAL PRIMARY KEY,
    saga_id VARCHAR(50) NOT NULL,
    operacion VARCHAR(10) NOT NULL,
    fase_anterior VARCHAR(40),
    fase_nueva VARCHAR(40),
    usuario_db VARCHAR(50) NOT NULL DEFAULT CURRENT_USER,
    fecha_cambio TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. ÍNDICES PARA CONSULTAS ANALÍTICAS Y AGENTES
CREATE INDEX IF NOT EXISTS idx_saga_fase ON saga_transactions (fase_actual);
CREATE INDEX IF NOT EXISTS idx_outbox_estatus ON outbox_events (estatus, fecha_creacion);
CREATE INDEX IF NOT EXISTS idx_auditoria_saga_fecha ON auditoria_transacciones (saga_id, fecha_cambio DESC);

-- 4. TRIGGERS (Auditoría automática y Cero Borrado Físico)
CREATE OR REPLACE FUNCTION fn_auditar_saga()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO auditoria_transacciones (saga_id, operacion, fase_anterior, fase_nueva)
        VALUES (NEW.saga_id, 'INSERT', NULL, NEW.fase_actual);
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO auditoria_transacciones (saga_id, operacion, fase_anterior, fase_nueva)
        VALUES (NEW.saga_id, 'UPDATE', OLD.fase_actual, NEW.fase_actual);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_auditar_saga ON saga_transactions;
CREATE TRIGGER trg_auditar_saga
AFTER INSERT OR UPDATE ON saga_transactions
FOR EACH ROW EXECUTE FUNCTION fn_auditar_saga();

CREATE OR REPLACE FUNCTION fn_bloquear_delete_saga()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Operacion prohibida: No se permite DELETE fisico sobre saga_transactions (id: %). Use compensacion.', OLD.saga_id;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_bloquear_delete_saga ON saga_transactions;
CREATE TRIGGER trg_bloquear_delete_saga
BEFORE DELETE ON saga_transactions
FOR EACH ROW EXECUTE FUNCTION fn_bloquear_delete_saga();

-- 5. PROCEDIMIENTOS ALMACENADOS (Outbox + Idempotencia + Concurrencia + Compensación)

-- 5.1 Registro de pago con clave de idempotencia y patrón Outbox atómico
CREATE OR REPLACE PROCEDURE sp_iniciar_saga_pago(
    p_saga_id VARCHAR,
    p_invoice_id VARCHAR,
    p_batch_id VARCHAR,
    p_monto NUMERIC,
    p_idempotency_key VARCHAR
)
LANGUAGE plpgsql
AS $$
BEGIN
    -- Validar idempotencia (evita pagos duplicados ante reintentos de red)
    IF EXISTS (SELECT 1 FROM idempotency_keys WHERE idempotency_key = p_idempotency_key) THEN
        RAISE EXCEPTION 'Clave de idempotencia duplicada (%): Transaccion rechazada.', p_idempotency_key;
    END IF;

    INSERT INTO idempotency_keys (idempotency_key, modulo)
    VALUES (p_idempotency_key, 'AR_AP_PAGOS');

    INSERT INTO saga_transactions (saga_id, invoice_id, batch_id, monto, fase_actual, nivel_aislamiento)
    VALUES (p_saga_id, p_invoice_id, p_batch_id, p_monto, 'LOCKED', 'SERIALIZABLE');

    -- Patrón Outbox en la misma transacción local
    INSERT INTO outbox_events (outbox_message_id, saga_id, event_code, event_name, payload)
    VALUES (
        'OUTBOX-' || p_saga_id || '-004',
        p_saga_id,
        'EVT-ERP-PAY-004',
        'AccountBalanceReservedEvent',
        jsonb_build_object('invoice_id', p_invoice_id, 'batch_id', p_batch_id, 'monto', p_monto)
    );
END;
$$;

-- 5.2 Acción compensatoria ante fallo en despacho bancario (Paso 7 -> EVT-ERP-PAY-003-COMPENSATE)
CREATE OR REPLACE PROCEDURE sp_compensar_saga_pago(
    p_saga_id VARCHAR,
    p_motivo TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE saga_transactions
    SET fase_actual = 'COMPENSATED',
        fecha_actualizacion = CURRENT_TIMESTAMP
    WHERE saga_id = p_saga_id;

    INSERT INTO outbox_events (outbox_message_id, saga_id, event_code, event_name, payload)
    VALUES (
        'OUTBOX-' || p_saga_id || '-COMP',
        p_saga_id,
        'EVT-ERP-PAY-003-COMPENSATE',
        'ReleaseAccountBalanceReservation',
        jsonb_build_object('saga_id', p_saga_id, 'motivo', p_motivo)
    );
END;
$$;

-- 5.3 Reserva de inventario MRP con bloqueo pesimista (SELECT ... FOR UPDATE)
CREATE OR REPLACE PROCEDURE sp_reservar_inventario_mrp(
    p_material_id VARCHAR,
    p_cantidad NUMERIC
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_stock_actual NUMERIC;
BEGIN
    SELECT stock INTO v_stock_actual
    FROM inventory_mrp
    WHERE material_id = p_material_id
    FOR UPDATE;

    IF v_stock_actual IS NULL THEN
        RAISE EXCEPTION 'Material % no encontrado.', p_material_id;
    END IF;

    IF v_stock_actual < p_cantidad THEN
        RAISE EXCEPTION 'Stock insuficiente para % (Disponible: %, Solicitado: %).', p_material_id, v_stock_actual, p_cantidad;
    END IF;

    UPDATE inventory_mrp
    SET stock = stock - p_cantidad
    WHERE material_id = p_material_id;
END;
$$;

-- 6. VISTAS PARA AGENTES INTELIGENTES
CREATE OR REPLACE VIEW vw_outbox_pendientes AS
SELECT o.outbox_message_id, o.saga_id, s.invoice_id, o.event_code, o.event_name, o.estatus, o.fecha_creacion
FROM outbox_events o
JOIN saga_transactions s ON s.saga_id = o.saga_id
WHERE o.estatus = 'PENDIENTE';

CREATE OR REPLACE VIEW vw_sagas_compensadas AS
SELECT s.saga_id, s.invoice_id, s.monto, s.fase_actual, a.fecha_cambio, a.usuario_db
FROM saga_transactions s
JOIN auditoria_transacciones a ON a.saga_id = s.saga_id
WHERE s.fase_actual = 'COMPENSATED' AND a.fase_nueva = 'COMPENSATED';

-- =========================================================================
-- 7. PRUEBAS DE VALIDACIÓN Y CONSULTAS ANALÍTICAS
-- =========================================================================

-- Datos de prueba MRP
INSERT INTO inventory_mrp (material_id, material_name, stock, reorder_point)
VALUES ('MAT-01', 'Placa Base ATX', 50, 15), ('MAT-02', 'Fuente 750W', 10, 20)
ON CONFLICT (material_id) DO NOTHING;

-- Prueba 1: Iniciar Saga de pago válida (crea registro, outbox y auditoría)
CALL sp_iniciar_saga_pago('SAGA-2026-01', 'INV-994812', 'PBATCH-20261110-88', 25000.00, 'IDEMP-INV-994812-01');

-- Prueba 2: Simular fallo bancario y disparar compensación
CALL sp_compensar_saga_pago('SAGA-2026-01', 'Timeout en gateway bancario (EVT-ERP-PAY-007)');

-- Prueba 3: Reserva segura de inventario MRP
CALL sp_reservar_inventario_mrp('MAT-01', 10);

-- Consultas de verificación (tomar captura de resultados para evidencias)
SELECT * FROM vw_outbox_pendientes;
SELECT * FROM vw_sagas_compensadas;
SELECT * FROM auditoria_transacciones ORDER BY fecha_cambio ASC;
SELECT material_id, material_name, stock, reorder_point FROM inventory_mrp WHERE stock < reorder_point;