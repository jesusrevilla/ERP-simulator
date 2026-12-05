# Propuesta de extensión de datos para MRP (PostgreSQL)

**Issue:** #230  
**Estado:** propuesta documental, no migración aplicada.

## Propósito

Proponer estructuras de soporte para proveedores, condiciones MOQ/MPQ, corridas MRP, candados, OC, OP, snapshots de BOM, operaciones, reservas, Kardex y auditoría.

## Advertencias antes de ejecutar

- El script no se ha ejecutado ni validado contra el esquema activo.
- Confirmar nombres, tipos y claves primarias de `products`, `materials`, `inventory` y `bill_of_materials` en las migraciones reales.
- Revisar política de nombres, permisos, índices y estrategia de migración del proyecto.
- Probar en una base desechable y generar rollback antes de cualquier ambiente compartido.
- Las claves foráneas hacia tablas existentes se dejan deliberadamente pendientes de confirmar.

## DDL propuesto

```sql
-- PROPUESTA ADITIVA - Issue #230 / 181591
-- PostgreSQL. No es una migracion aplicada ni validada contra el esquema activo.
-- Integra con products/materials/inventory existentes mediante claves de negocio
-- (product_code/material_code); agregar FKs despues de verificar tipos/PK reales.

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id BIGSERIAL PRIMARY KEY,
    supplier_code VARCHAR(40) NOT NULL UNIQUE,
    supplier_name VARCHAR(160) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_approved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS supplier_material_terms (
    supplier_material_term_id BIGSERIAL PRIMARY KEY,
    supplier_id BIGINT NOT NULL REFERENCES suppliers(supplier_id),
    material_code VARCHAR(40) NOT NULL,
    moq NUMERIC(14,3) NOT NULL CHECK (moq > 0),
    mpq NUMERIC(14,3) NOT NULL CHECK (mpq > 0),
    lead_time_working_days INTEGER NOT NULL CHECK (lead_time_working_days >= 0),
    calendar_code VARCHAR(40) NOT NULL DEFAULT 'DEFAULT',
    valid_from DATE NOT NULL DEFAULT CURRENT_DATE,
    valid_to DATE,
    CHECK (valid_to IS NULL OR valid_to >= valid_from),
    UNIQUE (supplier_id, material_code, valid_from)
);

CREATE TABLE IF NOT EXISTS mrp_runs (
    run_id UUID PRIMARY KEY,
    plant_code VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING','COMPLETED','FAILED','CANCELLED')) ,
    idempotency_key VARCHAR(120) NOT NULL UNIQUE,
    requested_by VARCHAR(80) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    error_code VARCHAR(80),
    CHECK (finished_at IS NULL OR finished_at >= started_at)
);

CREATE TABLE IF NOT EXISTS mrp_execution_lock (
    lock_name VARCHAR(100) PRIMARY KEY,
    owner_run_id UUID NOT NULL REFERENCES mrp_runs(run_id),
    acquired_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    CHECK (expires_at > acquired_at)
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    purchase_order_id UUID PRIMARY KEY,
    supplier_id BIGINT NOT NULL REFERENCES suppliers(supplier_id),
    status VARCHAR(24) NOT NULL CHECK (status IN ('DRAFT','PENDING_APPROVAL','SENT','PARTIALLY_RECEIVED','RECEIVED','CANCELLED')) ,
    order_date DATE NOT NULL,
    promised_date DATE,
    fixed_horizon_until DATE,
    first_receipt_at TIMESTAMPTZ,
    created_by VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (promised_date IS NULL OR promised_date >= order_date)
);

CREATE TABLE IF NOT EXISTS purchase_order_items (
    purchase_order_item_id BIGSERIAL PRIMARY KEY,
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(purchase_order_id),
    material_code VARCHAR(40) NOT NULL,
    net_requirement NUMERIC(14,3) NOT NULL CHECK (net_requirement >= 0),
    ordered_quantity NUMERIC(14,3) NOT NULL CHECK (ordered_quantity > 0),
    received_quantity NUMERIC(14,3) NOT NULL DEFAULT 0 CHECK (received_quantity >= 0),
    moq NUMERIC(14,3) NOT NULL CHECK (moq > 0),
    mpq NUMERIC(14,3) NOT NULL CHECK (mpq > 0),
    CHECK (received_quantity <= ordered_quantity)
);

CREATE TABLE IF NOT EXISTS production_orders (
    production_order_id UUID PRIMARY KEY,
    product_code VARCHAR(40) NOT NULL,
    planned_quantity NUMERIC(14,3) NOT NULL CHECK (planned_quantity > 0),
    produced_quantity NUMERIC(14,3) NOT NULL DEFAULT 0 CHECK (produced_quantity >= 0),
    status VARCHAR(24) NOT NULL CHECK (status IN ('PLANNED','RELEASED','IN_PROGRESS','ON_HOLD','CLOSED','CANCELLED')) ,
    bom_version VARCHAR(60) NOT NULL,
    route_version VARCHAR(60) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS op_bom_snapshot (
    snapshot_line_id BIGSERIAL PRIMARY KEY,
    production_order_id UUID NOT NULL REFERENCES production_orders(production_order_id),
    material_code VARCHAR(40) NOT NULL,
    quantity_per NUMERIC(14,6) NOT NULL CHECK (quantity_per > 0),
    bom_version VARCHAR(60) NOT NULL,
    UNIQUE (production_order_id, material_code)
);

CREATE TABLE IF NOT EXISTS production_operations (
    production_operation_id BIGSERIAL PRIMARY KEY,
    production_order_id UUID NOT NULL REFERENCES production_orders(production_order_id),
    sequence_no INTEGER NOT NULL CHECK (sequence_no > 0),
    operation_code VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('PENDING','IN_PROGRESS','COMPLETED','BLOCKED')) ,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    UNIQUE (production_order_id, sequence_no),
    CHECK (completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at))
);

CREATE TABLE IF NOT EXISTS inventory_reservations (
    reservation_id UUID PRIMARY KEY,
    production_order_id UUID NOT NULL REFERENCES production_orders(production_order_id),
    material_code VARCHAR(40) NOT NULL,
    quantity NUMERIC(14,3) NOT NULL CHECK (quantity > 0),
    status VARCHAR(16) NOT NULL CHECK (status IN ('ACTIVE','CONSUMED','RELEASED')) ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS kardex_movimientos (
    movement_id UUID PRIMARY KEY,
    material_code VARCHAR(40) NOT NULL,
    warehouse_code VARCHAR(40) NOT NULL,
    quantity_delta NUMERIC(14,3) NOT NULL CHECK (quantity_delta <> 0),
    movement_type VARCHAR(30) NOT NULL,
    reference_type VARCHAR(30) NOT NULL,
    reference_id VARCHAR(80) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by VARCHAR(80) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_kardex_material_warehouse_time
    ON kardex_movimientos(material_code, warehouse_code, occurred_at);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id UUID PRIMARY KEY,
    entity_name VARCHAR(60) NOT NULL,
    entity_id VARCHAR(80) NOT NULL,
    action VARCHAR(24) NOT NULL,
    before_data JSONB,
    after_data JSONB,
    actor_id VARCHAR(80) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    correlation_id VARCHAR(80)
);

CREATE INDEX IF NOT EXISTS ix_audit_entity_time
    ON audit_log(entity_name, entity_id, occurred_at);

-- Para reservar material: dentro de una transaccion, bloquear la fila del inventario
-- correspondiente con SELECT ... FOR UPDATE; validar disponible >= requerido;
-- registrar reserva y confirmar. El nombre/PK de la tabla inventory debe ajustarse
-- a la migracion real del repositorio.

-- Para cierre OP: insertar movimientos Kardex + actualizar inventario + marcar OP
-- CLOSED + insertar audit_log en UNA sola transaccion; ante cualquier error ROLLBACK.

```

## Controles transaccionales requeridos

### Reserva de inventario

Dentro de una transacción, bloquear la fila de inventario correspondiente (`SELECT ... FOR UPDATE`), calcular disponible, validar que cubra la cantidad solicitada, insertar la reserva y confirmar. Si no hay disponibilidad, no crear reserva parcial salvo que la regla de negocio lo permita explícitamente.

### Cierre de OP

Actualizar producción, inventario, Kardex, estado de OP y auditoría en una sola transacción. Ante cualquier error, ejecutar `ROLLBACK` completo. Para publicar eventos fuera de PostgreSQL, utilizar Outbox en la misma transacción.
