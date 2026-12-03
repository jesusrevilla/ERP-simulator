-- Integracion del agente 177876 con Business Partners.
-- No contiene registros de proveedores ni homologaciones inventados.

CREATE TABLE IF NOT EXISTS supplier_business_partner_map (
    supplier_code VARCHAR(20) PRIMARY KEY,
    card_code VARCHAR(50) NOT NULL UNIQUE,
    mapping_source VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (BTRIM(supplier_code) <> ''),
    CHECK (BTRIM(card_code) <> ''),
    CHECK (BTRIM(mapping_source) <> '')
);

CREATE TABLE IF NOT EXISTS supplier_homologations (
    card_code VARCHAR(50) PRIMARY KEY,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('APPROVED', 'SUSPENDED', 'REJECTED')),
    valid_from DATE NOT NULL,
    valid_until DATE,
    evidence_ref VARCHAR(255) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (card_code)
        REFERENCES supplier_business_partner_map(card_code),

    CHECK (BTRIM(card_code) <> ''),
    CHECK (BTRIM(evidence_ref) <> ''),
    CHECK (valid_until IS NULL OR valid_until >= valid_from)
);
