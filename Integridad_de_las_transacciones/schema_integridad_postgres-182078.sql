-- ============================================================================
-- Esquema de Integridad Transaccional del Simulador ERP (PostgreSQL 16+)
-- Autoría: 182078
-- Trazabilidad: RF-01..RF-05, RN-01..RN-05, RNF-01..RNF-03, Integridad de Datos
--
-- Notas de Alta Disponibilidad y Recuperación:
--   * RNF-02 (Failover): Configurar replicación física síncrona/streaming
--     (synchronous_commit = on, Patroni / pg_auto_failover) hacia nodo réplica.
--   * RNF-03 (RPO <= 15 min): Respaldo completo diario (pg_basebackup) y
--     archivado continuo WAL cada <= 15 min (archive_timeout = 900s) para PITR.
--   * Aislamiento: Operaciones financieras en SERIALIZABLE o REPEATABLE READ;
--     consultas y reportes en READ COMMITTED.
-- ============================================================================

CREATE TABLE IF NOT EXISTS usuarios_integridad (
    id SERIAL PRIMARY KEY,
    username VARCHAR(60) NOT NULL UNIQUE CHECK (length(trim(username)) > 0),
    nombre_completo VARCHAR(150) NOT NULL CHECK (length(trim(nombre_completo)) > 0),
    rol VARCHAR(40) NOT NULL CHECK (
        rol IN (
            'Administrador',
            'Contador General',
            'Gerente',
            'Crédito y Cobranza',
            'Ventas',
            'Compras',
            'Almacen',
            'Auditor',
            'Sistemas'
        )
    ),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS proveedores (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(30) NOT NULL UNIQUE CHECK (length(trim(codigo)) > 0),
    razon_social VARCHAR(180) NOT NULL CHECK (length(trim(razon_social)) > 0),
    tipo_persona VARCHAR(10) NOT NULL CHECK (tipo_persona IN ('MORAL', 'FISICA')),
    rfc VARCHAR(13) NOT NULL UNIQUE CHECK (
        (tipo_persona = 'MORAL' AND length(rfc) = 12 AND rfc ~ '^[A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}$')
        OR
        (tipo_persona = 'FISICA' AND length(rfc) = 13 AND rfc ~ '^[A-Z&Ñ]{4}[0-9]{6}[A-Z0-9]{3}$')
    ),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS clientes (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(30) NOT NULL UNIQUE CHECK (length(trim(codigo)) > 0),
    razon_social VARCHAR(180) NOT NULL CHECK (length(trim(razon_social)) > 0),
    tipo_persona VARCHAR(10) NOT NULL CHECK (tipo_persona IN ('MORAL', 'FISICA')),
    rfc VARCHAR(13) NOT NULL UNIQUE CHECK (
        (tipo_persona = 'MORAL' AND length(rfc) = 12 AND rfc ~ '^[A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}$')
        OR
        (tipo_persona = 'FISICA' AND length(rfc) = 13 AND rfc ~ '^[A-Z&Ñ]{4}[0-9]{6}[A-Z0-9]{3}$')
    ),
    limite_credito NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (limite_credito >= 0),
    saldo_pendiente NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (saldo_pendiente >= 0),
    saldo_vencido NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (saldo_vencido >= 0),
    historial_pagos NUMERIC(5,4) NOT NULL DEFAULT 1.0000 CHECK (historial_pagos BETWEEN 0 AND 1),
    dias_mora_max INTEGER NOT NULL DEFAULT 0 CHECK (dias_mora_max >= 0),
    antiguedad_meses INTEGER NOT NULL DEFAULT 12 CHECK (antiguedad_meses >= 0),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS productos (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE CHECK (length(trim(sku)) > 0),
    nombre VARCHAR(160) NOT NULL CHECK (length(trim(nombre)) > 0),
    precio_unitario NUMERIC(14,2) NOT NULL CHECK (precio_unitario > 0),
    costo_unitario NUMERIC(14,2) NOT NULL CHECK (costo_unitario > 0),
    existencia_fisica INTEGER NOT NULL DEFAULT 0,
    existencia_apartada INTEGER NOT NULL DEFAULT 0 CHECK (existencia_apartada >= 0),
    stock_minimo INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0),
    lead_time_dias INTEGER NOT NULL DEFAULT 7 CHECK (lead_time_dias > 0),
    permitir_negativo BOOLEAN NOT NULL DEFAULT FALSE,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_existencia_disponible_no_negativa
        CHECK (permitir_negativo OR (existencia_fisica >= 0 AND (existencia_fisica - existencia_apartada) >= 0))
);

CREATE TABLE IF NOT EXISTS cuentas_bancarias (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(40) NOT NULL UNIQUE,
    banco VARCHAR(100) NOT NULL,
    moneda CHAR(3) NOT NULL DEFAULT 'MXN',
    saldo NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (saldo >= 0),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    activa BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS consecutivos_folios (
    tipo_documento VARCHAR(40) PRIMARY KEY,
    prefijo VARCHAR(20) NOT NULL,
    ultimo_consecutivo BIGINT NOT NULL DEFAULT 0 CHECK (ultimo_consecutivo >= 0),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
);

CREATE TABLE IF NOT EXISTS catalogo_cuentas (
    codigo VARCHAR(30) PRIMARY KEY,
    nombre VARCHAR(140) NOT NULL,
    naturaleza VARCHAR(15) NOT NULL CHECK (naturaleza IN ('DEUDORA', 'ACREEDORA')),
    activa BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS periodos_contables (
    periodo CHAR(7) PRIMARY KEY CHECK (periodo ~ '^[0-9]{4}-[0-9]{2}$'),
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    estatus VARCHAR(15) NOT NULL DEFAULT 'ABIERTO' CHECK (estatus IN ('ABIERTO', 'CERRADO')),
    cerrado_por VARCHAR(60),
    cerrado_en TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS tipos_cambio_fix (
    id SERIAL PRIMARY KEY,
    fecha DATE NOT NULL,
    moneda_origen CHAR(3) NOT NULL,
    moneda_destino CHAR(3) NOT NULL DEFAULT 'MXN',
    tipo_cambio NUMERIC(12,6) NOT NULL CHECK (tipo_cambio > 0),
    fuente VARCHAR(40) NOT NULL DEFAULT 'BANXICO_FIX',
    UNIQUE (fecha, moneda_origen, moneda_destino)
);

CREATE TABLE IF NOT EXISTS recepciones_compra (
    id SERIAL PRIMARY KEY,
    folio VARCHAR(50) NOT NULL UNIQUE,
    proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE RESTRICT,
    fecha DATE NOT NULL,
    moneda CHAR(3) NOT NULL DEFAULT 'MXN',
    tipo_cambio NUMERIC(12,6) NOT NULL DEFAULT 1.0 CHECK (tipo_cambio > 0),
    total NUMERIC(14,2) NOT NULL CHECK (total > 0),
    estatus VARCHAR(20) NOT NULL DEFAULT 'CONFIRMADA' CHECK (estatus IN ('CONFIRMADA', 'CANCELADA')),
    usuario VARCHAR(60) NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS recepcion_partidas (
    id SERIAL PRIMARY KEY,
    recepcion_id INTEGER NOT NULL REFERENCES recepciones_compra(id) ON DELETE RESTRICT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    costo_unitario NUMERIC(14,2) NOT NULL CHECK (costo_unitario > 0),
    subtotal NUMERIC(14,2) NOT NULL CHECK (subtotal > 0)
);

CREATE TABLE IF NOT EXISTS cuentas_por_pagar (
    id SERIAL PRIMARY KEY,
    folio VARCHAR(50) NOT NULL UNIQUE,
    recepcion_id INTEGER NOT NULL REFERENCES recepciones_compra(id) ON DELETE RESTRICT,
    proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE RESTRICT,
    fecha_emision DATE NOT NULL,
    moneda CHAR(3) NOT NULL DEFAULT 'MXN',
    tipo_cambio_origen NUMERIC(12,6) NOT NULL DEFAULT 1.0 CHECK (tipo_cambio_origen > 0),
    monto_moneda_origen NUMERIC(14,2) NOT NULL CHECK (monto_moneda_origen > 0),
    monto_mxn NUMERIC(14,2) NOT NULL CHECK (monto_mxn > 0),
    saldo_pendiente_origen NUMERIC(14,2) NOT NULL CHECK (saldo_pendiente_origen >= 0),
    estatus VARCHAR(25) NOT NULL DEFAULT 'PENDIENTE' CHECK (estatus IN ('PENDIENTE', 'PENDIENTE_FACTURA', 'PAGADA', 'CANCELADA')),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS polizas_contables (
    id SERIAL PRIMARY KEY,
    folio VARCHAR(50) NOT NULL UNIQUE,
    fecha DATE NOT NULL,
    periodo CHAR(7) NOT NULL REFERENCES periodos_contables(periodo) ON DELETE RESTRICT,
    modulo_origen VARCHAR(40) NOT NULL,
    documento_origen_tipo VARCHAR(40) NOT NULL,
    documento_origen_id INTEGER,
    concepto TEXT NOT NULL,
    es_ajuste BOOLEAN NOT NULL DEFAULT FALSE,
    autorizado_por VARCHAR(80),
    total_cargos NUMERIC(14,2) NOT NULL CHECK (total_cargos >= 0),
    total_abonos NUMERIC(14,2) NOT NULL CHECK (total_abonos >= 0),
    estatus VARCHAR(20) NOT NULL DEFAULT 'APLICADA' CHECK (estatus IN ('APLICADA', 'REVERTIDA')),
    usuario VARCHAR(60) NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_poliza_cuadrada CHECK (total_cargos = total_abonos)
);

CREATE TABLE IF NOT EXISTS poliza_partidas (
    id SERIAL PRIMARY KEY,
    poliza_id INTEGER NOT NULL REFERENCES polizas_contables(id) ON DELETE RESTRICT,
    cuenta_codigo VARCHAR(30) NOT NULL REFERENCES catalogo_cuentas(codigo) ON DELETE RESTRICT,
    descripcion TEXT NOT NULL DEFAULT '',
    cargo NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (cargo >= 0),
    abono NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (abono >= 0),
    CHECK ((cargo > 0 AND abono = 0) OR (abono > 0 AND cargo = 0))
);

CREATE TABLE IF NOT EXISTS bitacora_auditoria (
    id BIGSERIAL PRIMARY KEY,
    usuario VARCHAR(60) NOT NULL,
    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    direccion_ip INET NOT NULL,
    modulo VARCHAR(50) NOT NULL,
    accion VARCHAR(60) NOT NULL,
    entidad VARCHAR(60) NOT NULL,
    entidad_id VARCHAR(80) NOT NULL,
    monto NUMERIC(14,2) DEFAULT 0.00,
    valores_antes JSONB,
    valores_despues JSONB,
    hash_previo CHAR(64) NOT NULL,
    hash_registro CHAR(64) NOT NULL UNIQUE
);

-- Inmutabilidad estricta de bitácora (RF-03)
CREATE OR REPLACE FUNCTION fn_proteger_bitacora_inmutable()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'RF-03: La bitácora de auditoría es inmutable y no puede modificarse ni borrarse';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_pg_bitacora_inmutable ON bitacora_auditoria;
CREATE TRIGGER trg_pg_bitacora_inmutable
BEFORE UPDATE OR DELETE ON bitacora_auditoria
FOR EACH ROW EXECUTE FUNCTION fn_proteger_bitacora_inmutable();

-- Prohibición de borrado físico de documentos confirmados (RF-05)
CREATE OR REPLACE FUNCTION fn_prohibir_borrado_documento_confirmado()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.estatus IN ('CONFIRMADA', 'CONFIRMADO', 'APLICADA') THEN
        RAISE EXCEPTION 'RF-05: Prohibido el borrado físico de documentos confirmados; genere documento inverso';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_pg_recepciones_no_delete ON recepciones_compra;
CREATE TRIGGER trg_pg_recepciones_no_delete
BEFORE DELETE ON recepciones_compra
FOR EACH ROW EXECUTE FUNCTION fn_prohibir_borrado_documento_confirmado();

DROP TRIGGER IF EXISTS trg_pg_polizas_no_delete ON polizas_contables;
CREATE TRIGGER trg_pg_polizas_no_delete
BEFORE DELETE ON polizas_contables
FOR EACH ROW EXECUTE FUNCTION fn_prohibir_borrado_documento_confirmado();

-- Procedimiento almacenado con aislamiento y bloqueo pesimista (RF-01, RF-02, RN-02)
CREATE OR REPLACE PROCEDURE sp_reservar_stock_optimista(
    p_producto_id INTEGER,
    p_cantidad INTEGER,
    p_version_esperada INTEGER
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_filas INTEGER;
BEGIN
    IF p_cantidad <= 0 THEN
        RAISE EXCEPTION 'Cantidad a reservar debe ser mayor a cero';
    END IF;

    UPDATE productos
    SET existencia_apartada = existencia_apartada + p_cantidad,
        version = version + 1
    WHERE id = p_producto_id
      AND version = p_version_esperada
      AND (permitir_negativo OR (existencia_fisica - existencia_apartada - p_cantidad) >= 0);

    GET DIAGNOSTICS v_filas = ROW_COUNT;
    IF v_filas = 0 THEN
        RAISE EXCEPTION 'RF-02/RN-02: Conflicto de concurrencia (versión desactualizada) o existencia insuficiente';
    END IF;
END;
$$;
