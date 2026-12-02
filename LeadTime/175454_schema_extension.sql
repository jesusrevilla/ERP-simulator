-- Diseño lógico propuesto; no ejecutado contra GitHub ni contra una BD real.
-- Complementa sql/init.sql sin modificar sus tablas existentes.

CREATE TABLE routing_operation (
    id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    code VARCHAR(40) NOT NULL,
    name VARCHAR(120) NOT NULL,
    sequence_no INTEGER NOT NULL CHECK (sequence_no > 0),
    setup_minutes INTEGER NOT NULL DEFAULT 0 CHECK (setup_minutes >= 0),
    process_minutes INTEGER NOT NULL CHECK (process_minutes > 0),
    resource_code VARCHAR(40) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    source VARCHAR(30) NOT NULL DEFAULT 'SIMULATION',
    UNIQUE(product_id, code, valid_from)
);

CREATE TABLE operation_dependency (
    operation_id INTEGER NOT NULL REFERENCES routing_operation(id),
    predecessor_id INTEGER NOT NULL REFERENCES routing_operation(id),
    PRIMARY KEY(operation_id, predecessor_id),
    CHECK(operation_id <> predecessor_id)
);

CREATE TABLE operation_material (
    operation_id INTEGER NOT NULL REFERENCES routing_operation(id),
    material_id INTEGER NOT NULL REFERENCES materials(id),
    quantity_required NUMERIC(12,3) NOT NULL CHECK(quantity_required > 0),
    PRIMARY KEY(operation_id, material_id)
);

CREATE TABLE material_availability (
    material_id INTEGER NOT NULL REFERENCES materials(id),
    available_at TIMESTAMP NOT NULL,
    quantity_available NUMERIC(12,3) NOT NULL CHECK(quantity_available >= 0),
    source VARCHAR(30) NOT NULL,
    PRIMARY KEY(material_id, available_at, source)
);

CREATE TABLE production_plan (
    id BIGSERIAL PRIMARY KEY,
    sales_order_id INTEGER NOT NULL REFERENCES sales_orders(id),
    version INTEGER NOT NULL CHECK(version > 0),
    status VARCHAR(20) NOT NULL CHECK(status IN ('DRAFT','SIMULATED','APPROVED','REJECTED')),
    calculated_at TIMESTAMP NOT NULL,
    simulated BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE(sales_order_id, version)
);

CREATE TABLE production_plan_operation (
    plan_id BIGINT NOT NULL REFERENCES production_plan(id),
    operation_id INTEGER NOT NULL REFERENCES routing_operation(id),
    planned_start TIMESTAMP,
    planned_end TIMESTAMP,
    wait_material_minutes INTEGER NOT NULL DEFAULT 0 CHECK(wait_material_minutes >= 0),
    wait_dependency_minutes INTEGER NOT NULL DEFAULT 0 CHECK(wait_dependency_minutes >= 0),
    critical BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY(plan_id, operation_id)
);

