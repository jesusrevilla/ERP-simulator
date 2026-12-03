-- ============================================================================
-- Esquema de Integridad Transaccional del Simulador ERP (SQLite)
-- Autoría: 182078
-- Trazabilidad: RF-01..RF-05, RN-01..RN-05, RNF-01..RNF-03, Integridad de Datos
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. Seguridad, Roles y Usuarios (Planeación funcional: Matriz de roles)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usuarios_integridad (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE CHECK (length(trim(username)) > 0),
    nombre_completo TEXT NOT NULL CHECK (length(trim(nombre_completo)) > 0),
    rol TEXT NOT NULL CHECK (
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
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 2. Catálogos Maestros con Integridad de Dominio (RFC 12/13, ON DELETE RESTRICT)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS proveedores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE CHECK (length(trim(codigo)) > 0),
    razon_social TEXT NOT NULL CHECK (length(trim(razon_social)) > 0),
    tipo_persona TEXT NOT NULL CHECK (tipo_persona IN ('MORAL', 'FISICA')),
    rfc TEXT NOT NULL UNIQUE CHECK (
        (tipo_persona = 'MORAL' AND length(rfc) = 12
            AND rfc GLOB '[A-Z&Ñ][A-Z&Ñ][A-Z&Ñ][0-9][0-9][0-9][0-9][0-9][0-9][A-Z0-9][A-Z0-9][A-Z0-9]')
        OR
        (tipo_persona = 'FISICA' AND length(rfc) = 13
            AND rfc GLOB '[A-Z&Ñ][A-Z&Ñ][A-Z&Ñ][A-Z&Ñ][0-9][0-9][0-9][0-9][0-9][0-9][A-Z0-9][A-Z0-9][A-Z0-9]')
    ),
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE CHECK (length(trim(codigo)) > 0),
    razon_social TEXT NOT NULL CHECK (length(trim(razon_social)) > 0),
    tipo_persona TEXT NOT NULL CHECK (tipo_persona IN ('MORAL', 'FISICA')),
    rfc TEXT NOT NULL UNIQUE CHECK (
        (tipo_persona = 'MORAL' AND length(rfc) = 12
            AND rfc GLOB '[A-Z&Ñ][A-Z&Ñ][A-Z&Ñ][0-9][0-9][0-9][0-9][0-9][0-9][A-Z0-9][A-Z0-9][A-Z0-9]')
        OR
        (tipo_persona = 'FISICA' AND length(rfc) = 13
            AND rfc GLOB '[A-Z&Ñ][A-Z&Ñ][A-Z&Ñ][A-Z&Ñ][0-9][0-9][0-9][0-9][0-9][0-9][A-Z0-9][A-Z0-9][A-Z0-9]')
    ),
    limite_credito REAL NOT NULL DEFAULT 0.0 CHECK (limite_credito >= 0),
    saldo_pendiente REAL NOT NULL DEFAULT 0.0 CHECK (saldo_pendiente >= 0),
    saldo_vencido REAL NOT NULL DEFAULT 0.0 CHECK (saldo_vencido >= 0),
    historial_pagos REAL NOT NULL DEFAULT 1.0 CHECK (historial_pagos >= 0.0 AND historial_pagos <= 1.0),
    dias_mora_max INTEGER NOT NULL DEFAULT 0 CHECK (dias_mora_max >= 0),
    antiguedad_meses INTEGER NOT NULL DEFAULT 12 CHECK (antiguedad_meses >= 0),
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Productos con control de versión (RF-02) y existencias físicas/apartadas (RN-02)
CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL UNIQUE CHECK (length(trim(sku)) > 0),
    nombre TEXT NOT NULL CHECK (length(trim(nombre)) > 0),
    precio_unitario REAL NOT NULL CHECK (precio_unitario > 0),
    costo_unitario REAL NOT NULL CHECK (costo_unitario > 0),
    existencia_fisica INTEGER NOT NULL DEFAULT 0,
    existencia_apartada INTEGER NOT NULL DEFAULT 0 CHECK (existencia_apartada >= 0),
    stock_minimo INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0),
    lead_time_dias INTEGER NOT NULL DEFAULT 7 CHECK (lead_time_dias > 0),
    permitir_negativo INTEGER NOT NULL DEFAULT 0 CHECK (permitir_negativo IN (0, 1)),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    CHECK (permitir_negativo = 1 OR (existencia_fisica >= 0 AND (existencia_fisica - existencia_apartada) >= 0))
);

-- Recursos críticos adicionales con bloqueo optimista (RF-02)
CREATE TABLE IF NOT EXISTS cuentas_bancarias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE CHECK (length(trim(codigo)) > 0),
    banco TEXT NOT NULL CHECK (length(trim(banco)) > 0),
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    saldo REAL NOT NULL DEFAULT 0.0 CHECK (saldo >= 0),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    activa INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0, 1))
);

CREATE TABLE IF NOT EXISTS consecutivos_folios (
    tipo_documento TEXT PRIMARY KEY CHECK (length(trim(tipo_documento)) > 0),
    prefijo TEXT NOT NULL CHECK (length(trim(prefijo)) > 0),
    ultimo_consecutivo INTEGER NOT NULL DEFAULT 0 CHECK (ultimo_consecutivo >= 0),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
);

-- ----------------------------------------------------------------------------
-- 3. Contabilidad, Periodos y Tipos de Cambio FIX (RN-01, RN-03, RN-04)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS catalogo_cuentas (
    codigo TEXT PRIMARY KEY CHECK (length(trim(codigo)) > 0),
    nombre TEXT NOT NULL CHECK (length(trim(nombre)) > 0),
    naturaleza TEXT NOT NULL CHECK (naturaleza IN ('DEUDORA', 'ACREEDORA')),
    activa INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0, 1))
);

CREATE TABLE IF NOT EXISTS periodos_contables (
    periodo TEXT PRIMARY KEY CHECK (periodo GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    fecha_inicio TEXT NOT NULL,
    fecha_fin TEXT NOT NULL,
    estatus TEXT NOT NULL DEFAULT 'ABIERTO' CHECK (estatus IN ('ABIERTO', 'CERRADO')),
    cerrado_por TEXT,
    cerrado_en TEXT
);

CREATE TABLE IF NOT EXISTS tipos_cambio_fix (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL CHECK (fecha GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    moneda_origen TEXT NOT NULL CHECK (length(moneda_origen) = 3),
    moneda_destino TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda_destino) = 3),
    tipo_cambio REAL NOT NULL CHECK (tipo_cambio > 0),
    fuente TEXT NOT NULL DEFAULT 'BANXICO_FIX',
    UNIQUE (fecha, moneda_origen, moneda_destino)
);

-- ----------------------------------------------------------------------------
-- 4. Compras, Recepciones y Cuentas por Pagar (RF-01, TU-01, TU-02, TF-01)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ordenes_compra (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE RESTRICT,
    fecha TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio > 0),
    estatus TEXT NOT NULL DEFAULT 'ABIERTA' CHECK (estatus IN ('ABIERTA', 'RECIBIDA', 'CANCELADA')),
    usuario TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recepciones_compra (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    orden_compra_id INTEGER REFERENCES ordenes_compra(id) ON DELETE RESTRICT,
    proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE RESTRICT,
    fecha TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio > 0),
    total REAL NOT NULL CHECK (total > 0),
    estatus TEXT NOT NULL DEFAULT 'CONFIRMADA' CHECK (estatus IN ('CONFIRMADA', 'CANCELADA')),
    usuario TEXT NOT NULL,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS recepcion_partidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recepcion_id INTEGER NOT NULL REFERENCES recepciones_compra(id) ON DELETE RESTRICT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    costo_unitario REAL NOT NULL CHECK (costo_unitario > 0),
    subtotal REAL NOT NULL CHECK (subtotal > 0)
);

CREATE TABLE IF NOT EXISTS cuentas_por_pagar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    recepcion_id INTEGER NOT NULL REFERENCES recepciones_compra(id) ON DELETE RESTRICT,
    proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE RESTRICT,
    fecha_emision TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio_origen REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio_origen > 0),
    monto_moneda_origen REAL NOT NULL CHECK (monto_moneda_origen > 0),
    monto_mxn REAL NOT NULL CHECK (monto_mxn > 0),
    saldo_pendiente_origen REAL NOT NULL CHECK (saldo_pendiente_origen >= 0),
    estatus TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (estatus IN ('PENDIENTE', 'PENDIENTE_FACTURA', 'PAGADA', 'CANCELADA')),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 5. Ventas, Facturas, CxC y Pagos (RN-02, RN-04, RN-05, TF-02, TF-03)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pedidos_venta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    fecha TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio > 0),
    es_credito INTEGER NOT NULL DEFAULT 0 CHECK (es_credito IN (0, 1)),
    total REAL NOT NULL CHECK (total > 0),
    estatus TEXT NOT NULL DEFAULT 'BORRADOR' CHECK (
        estatus IN ('BORRADOR', 'CONFIRMADO', 'CANCELADO', 'Pago revertido')
    ),
    autorizado_credito_por TEXT,
    autorizado_negativo_por TEXT,
    usuario TEXT NOT NULL,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pedido_partidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos_venta(id) ON DELETE RESTRICT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario REAL NOT NULL CHECK (precio_unitario > 0),
    subtotal REAL NOT NULL CHECK (subtotal > 0)
);

CREATE TABLE IF NOT EXISTS facturas_venta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    pedido_id INTEGER NOT NULL REFERENCES pedidos_venta(id) ON DELETE RESTRICT,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    fecha TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio > 0),
    subtotal REAL NOT NULL CHECK (subtotal > 0),
    iva REAL NOT NULL CHECK (iva >= 0),
    total REAL NOT NULL CHECK (total > 0),
    cfdi_uuid TEXT UNIQUE,
    estatus TEXT NOT NULL DEFAULT 'CONFIRMADA' CHECK (estatus IN ('CONFIRMADA', 'CANCELADA')),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cuentas_por_cobrar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    factura_id INTEGER NOT NULL REFERENCES facturas_venta(id) ON DELETE RESTRICT,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    fecha_emision TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio_origen REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio_origen > 0),
    monto_moneda_origen REAL NOT NULL CHECK (monto_moneda_origen > 0),
    monto_mxn REAL NOT NULL CHECK (monto_mxn > 0),
    saldo_pendiente_origen REAL NOT NULL CHECK (saldo_pendiente_origen >= 0),
    estatus TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (estatus IN ('PENDIENTE', 'PAGADA', 'CANCELADA')),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pagos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL CHECK (tipo IN ('COBRO_CLIENTE', 'PAGO_PROVEEDOR')),
    referencia_id INTEGER NOT NULL,
    cuenta_bancaria_id INTEGER REFERENCES cuentas_bancarias(id) ON DELETE RESTRICT,
    fecha_pago TEXT NOT NULL,
    moneda TEXT NOT NULL DEFAULT 'MXN' CHECK (length(moneda) = 3),
    tipo_cambio_pago REAL NOT NULL DEFAULT 1.0 CHECK (tipo_cambio_pago > 0),
    monto_moneda_origen REAL NOT NULL CHECK (monto_moneda_origen > 0),
    monto_mxn REAL NOT NULL CHECK (monto_mxn > 0),
    diferencia_cambiaria_mxn REAL NOT NULL DEFAULT 0.0,
    referencia_pasarela TEXT,
    estatus TEXT NOT NULL DEFAULT 'CONFIRMADO' CHECK (estatus IN ('CONFIRMADO', 'REVERTIDO', 'CANCELADO')),
    usuario TEXT NOT NULL,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 6. Kárdex de Inventario y Pólizas Contables (RF-01, RN-01, RN-03)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS movimientos_inventario (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    tipo_movimiento TEXT NOT NULL CHECK (
        tipo_movimiento IN ('RECEPCION', 'VENTA', 'CANCELACION_VENTA', 'CANCELACION_RECEPCION', 'AJUSTE', 'RESERVA', 'LIBERACION')
    ),
    cantidad_delta INTEGER NOT NULL CHECK (cantidad_delta <> 0),
    documento_tipo TEXT NOT NULL,
    documento_id INTEGER NOT NULL,
    fecha TEXT NOT NULL,
    usuario TEXT NOT NULL,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS polizas_contables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT NOT NULL UNIQUE,
    fecha TEXT NOT NULL,
    periodo TEXT NOT NULL REFERENCES periodos_contables(periodo) ON DELETE RESTRICT,
    modulo_origen TEXT NOT NULL,
    documento_origen_tipo TEXT NOT NULL,
    documento_origen_id INTEGER,
    concepto TEXT NOT NULL CHECK (length(trim(concepto)) > 0),
    es_ajuste INTEGER NOT NULL DEFAULT 0 CHECK (es_ajuste IN (0, 1)),
    autorizado_por TEXT,
    total_cargos REAL NOT NULL CHECK (total_cargos >= 0),
    total_abonos REAL NOT NULL CHECK (total_abonos >= 0),
    estatus TEXT NOT NULL DEFAULT 'APLICADA' CHECK (estatus IN ('APLICADA', 'REVERTIDA')),
    usuario TEXT NOT NULL,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ABS(total_cargos - total_abonos) < 0.005)
);

CREATE TABLE IF NOT EXISTS poliza_partidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    poliza_id INTEGER NOT NULL REFERENCES polizas_contables(id) ON DELETE RESTRICT,
    cuenta_codigo TEXT NOT NULL REFERENCES catalogo_cuentas(codigo) ON DELETE RESTRICT,
    descripcion TEXT NOT NULL DEFAULT '',
    cargo REAL NOT NULL DEFAULT 0.0 CHECK (cargo >= 0),
    abono REAL NOT NULL DEFAULT 0.0 CHECK (abono >= 0),
    CHECK ((cargo > 0 AND abono = 0) OR (abono > 0 AND cargo = 0))
);

-- ----------------------------------------------------------------------------
-- 7. Documentos Inversos (RF-05)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS documentos_inversos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio_inverso TEXT NOT NULL UNIQUE,
    documento_origen_tipo TEXT NOT NULL CHECK (documento_origen_tipo IN ('FACTURA', 'RECEPCION', 'PAGO')),
    documento_origen_id INTEGER NOT NULL,
    motivo TEXT NOT NULL CHECK (length(trim(motivo)) > 0),
    poliza_inversa_id INTEGER REFERENCES polizas_contables(id) ON DELETE RESTRICT,
    usuario TEXT NOT NULL,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (documento_origen_tipo, documento_origen_id)
);

-- ----------------------------------------------------------------------------
-- 8. Bitácora Inmutable de Auditoría (RF-03)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bitacora_auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario TEXT NOT NULL CHECK (length(trim(usuario)) > 0),
    fecha_hora TEXT NOT NULL,
    direccion_ip TEXT NOT NULL CHECK (length(trim(direccion_ip)) > 0),
    modulo TEXT NOT NULL CHECK (length(trim(modulo)) > 0),
    accion TEXT NOT NULL CHECK (length(trim(accion)) > 0),
    entidad TEXT NOT NULL CHECK (length(trim(entidad)) > 0),
    entidad_id TEXT NOT NULL,
    monto REAL DEFAULT 0.0,
    valores_antes TEXT,
    valores_despues TEXT,
    hash_previo TEXT NOT NULL,
    hash_registro TEXT NOT NULL UNIQUE
);

CREATE TRIGGER IF NOT EXISTS trg_bitacora_no_update
BEFORE UPDATE ON bitacora_auditoria
BEGIN
    SELECT RAISE(ABORT, 'RF-03: La bitácora de auditoría es inmutable y no puede modificarse');
END;

CREATE TRIGGER IF NOT EXISTS trg_bitacora_no_delete
BEFORE DELETE ON bitacora_auditoria
BEGIN
    SELECT RAISE(ABORT, 'RF-03: La bitácora de auditoría es inmutable y no puede borrarse');
END;

-- Protección contra borrado físico de documentos confirmados (RF-05)
CREATE TRIGGER IF NOT EXISTS trg_recepciones_no_delete
BEFORE DELETE ON recepciones_compra
WHEN OLD.estatus = 'CONFIRMADA'
BEGIN
    SELECT RAISE(ABORT, 'RF-05: Prohibido el borrado físico de recepciones confirmadas; genere documento inverso');
END;

CREATE TRIGGER IF NOT EXISTS trg_facturas_no_delete
BEFORE DELETE ON facturas_venta
WHEN OLD.estatus = 'CONFIRMADA'
BEGIN
    SELECT RAISE(ABORT, 'RF-05: Prohibido el borrado físico de facturas confirmadas; genere documento inverso');
END;

CREATE TRIGGER IF NOT EXISTS trg_pagos_no_delete
BEFORE DELETE ON pagos
WHEN OLD.estatus = 'CONFIRMADO'
BEGIN
    SELECT RAISE(ABORT, 'RF-05: Prohibido el borrado físico de pagos confirmados; genere documento inverso');
END;

CREATE TRIGGER IF NOT EXISTS trg_polizas_no_delete
BEFORE DELETE ON polizas_contables
WHEN OLD.estatus = 'APLICADA'
BEGIN
    SELECT RAISE(ABORT, 'RF-05: Prohibido el borrado físico de pólizas aplicadas; genere póliza inversa');
END;

-- ----------------------------------------------------------------------------
-- 9. Cola de Reintentos Idempotentes (RF-04, TU-05)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cola_reintentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    idempotency_key TEXT NOT NULL UNIQUE CHECK (length(trim(idempotency_key)) > 0),
    servicio_externo TEXT NOT NULL CHECK (length(trim(servicio_externo)) > 0),
    payload_json TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (
        estado IN ('PENDIENTE', 'EN_PROCESO', 'COMPLETADO', 'FALLIDO_DEFINITIVO')
    ),
    intentos INTEGER NOT NULL DEFAULT 0 CHECK (intentos >= 0),
    max_intentos INTEGER NOT NULL DEFAULT 5 CHECK (max_intentos >= 1),
    proximo_reintento TEXT,
    cfdi_uuid TEXT,
    respuesta_json TEXT,
    ultimo_error TEXT,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 10. Orquestador Saga (RF-01, RF-05, TF-03)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS saga_ejecuciones (
    saga_id TEXT PRIMARY KEY,
    tipo_operacion TEXT NOT NULL,
    referencia_entidad TEXT NOT NULL,
    estado TEXT NOT NULL CHECK (
        estado IN ('iniciada', 'cobrada', 'registrada', 'completada', 'compensando', 'revertida', 'fallida')
    ),
    iniciada_en TEXT NOT NULL,
    actualizada_en TEXT NOT NULL,
    duracion_compensacion_seg REAL,
    detalle TEXT
);

CREATE TABLE IF NOT EXISTS saga_pasos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    saga_id TEXT NOT NULL REFERENCES saga_ejecuciones(saga_id) ON DELETE RESTRICT,
    orden INTEGER NOT NULL CHECK (orden >= 1),
    nombre_paso TEXT NOT NULL,
    estado TEXT NOT NULL CHECK (estado IN ('PENDIENTE', 'EJECUTADO', 'FALLIDO', 'COMPENSADO')),
    resultado_json TEXT,
    ejecutado_en TEXT NOT NULL
);

-- ----------------------------------------------------------------------------
-- 11. Soporte de Agentes IA: Demanda, Conciliación Nocturna y Alertas
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS demanda_historica (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    periodo_indice INTEGER NOT NULL CHECK (periodo_indice >= 0),
    fecha TEXT NOT NULL,
    cantidad_demandada REAL NOT NULL CHECK (cantidad_demandada >= 0)
);

CREATE TABLE IF NOT EXISTS lotes_conciliacion (
    lote_id TEXT PRIMARY KEY,
    fecha_corte TEXT NOT NULL,
    dominio TEXT NOT NULL CHECK (dominio IN ('INVENTARIO', 'CLIENTES', 'PROVEEDORES', 'CONTABILIDAD')),
    hash_movimientos_sha256 TEXT NOT NULL,
    hash_saldos_sha256 TEXT NOT NULL,
    total_movimientos REAL NOT NULL,
    total_saldos REAL NOT NULL,
    conciliado INTEGER NOT NULL CHECK (conciliado IN (0, 1)),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alertas_integridad (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agente TEXT NOT NULL,
    severidad TEXT NOT NULL CHECK (severidad IN ('BAJA', 'MEDIA', 'ALTA', 'CRITICA')),
    destinatario TEXT NOT NULL,
    codigo TEXT NOT NULL,
    referencia TEXT NOT NULL,
    mensaje TEXT NOT NULL,
    metadata_json TEXT,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Índices de rendimiento (RNF-01: < 2s con 300 usuarios concurrentes)
CREATE INDEX IF NOT EXISTS idx_mov_inv_producto_fecha ON movimientos_inventario(producto_id, fecha);
CREATE INDEX IF NOT EXISTS idx_polizas_periodo_fecha ON polizas_contables(periodo, fecha);
CREATE INDEX IF NOT EXISTS idx_poliza_partidas_poliza ON poliza_partidas(poliza_id);
CREATE INDEX IF NOT EXISTS idx_bitacora_usuario_fecha ON bitacora_auditoria(usuario, fecha_hora);
CREATE INDEX IF NOT EXISTS idx_bitacora_modulo_accion ON bitacora_auditoria(modulo, accion);
CREATE INDEX IF NOT EXISTS idx_reintentos_estado ON cola_reintentos(estado, proximo_reintento);
CREATE INDEX IF NOT EXISTS idx_demanda_producto_idx ON demanda_historica(producto_id, periodo_indice);
