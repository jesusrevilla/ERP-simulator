-- Esquema relacional para Recibos y Entregas (PostgreSQL / SQL estándar)
-- Matrícula: 179019 | Proyecto: ERP-simulator

CREATE TABLE IF NOT EXISTS socios_negocio (
    id_socio SERIAL PRIMARY KEY,
    codigo_socio VARCHAR(20) UNIQUE NOT NULL,
    nombre_razon_social VARCHAR(150) NOT NULL,
    tipo_socio VARCHAR(15) NOT NULL CHECK (tipo_socio IN ('PROVEEDOR', 'CLIENTE')),
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS productos_inventario (
    id_producto SERIAL PRIMARY KEY,
    sku VARCHAR(30) UNIQUE NOT NULL,
    nombre_producto VARCHAR(150) NOT NULL,
    unidad_medida VARCHAR(20) NOT NULL DEFAULT 'PZA',
    stock_actual NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (stock_actual >= 0),
    costo_promedio NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (costo_promedio >= 0)
);

CREATE TABLE IF NOT EXISTS recibos_mercancia (
    id_recibo SERIAL PRIMARY KEY,
    folio_recibo VARCHAR(30) UNIQUE NOT NULL,
    id_proveedor INT NOT NULL REFERENCES socios_negocio(id_socio),
    fecha_recibo TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    almacen VARCHAR(50) NOT NULL DEFAULT 'ALM-PRINCIPAL',
    estado VARCHAR(20) NOT NULL DEFAULT 'REGISTRADO' CHECK (estado IN ('BORRADOR', 'REGISTRADO', 'CANCELADO')),
    observaciones TEXT
);

CREATE TABLE IF NOT EXISTS detalle_recibos_mercancia (
    id_detalle_recibo SERIAL PRIMARY KEY,
    id_recibo INT NOT NULL REFERENCES recibos_mercancia(id_recibo) ON DELETE CASCADE,
    id_producto INT NOT NULL REFERENCES productos_inventario(id_producto),
    cantidad NUMERIC(12, 2) NOT NULL CHECK (cantidad > 0),
    costo_unitario NUMERIC(12, 2) NOT NULL CHECK (costo_unitario >= 0)
);

CREATE TABLE IF NOT EXISTS entregas_mercancia (
    id_entrega SERIAL PRIMARY KEY,
    folio_entrega VARCHAR(30) UNIQUE NOT NULL,
    id_cliente INT NOT NULL REFERENCES socios_negocio(id_socio),
    fecha_entrega TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    almacen VARCHAR(50) NOT NULL DEFAULT 'ALM-PRINCIPAL',
    estado VARCHAR(20) NOT NULL DEFAULT 'REGISTRADA' CHECK (estado IN ('BORRADOR', 'REGISTRADA', 'CANCELADA')),
    observaciones TEXT
);

CREATE TABLE IF NOT EXISTS detalle_entregas_mercancia (
    id_detalle_entrega SERIAL PRIMARY KEY,
    id_entrega INT NOT NULL REFERENCES entregas_mercancia(id_entrega) ON DELETE CASCADE,
    id_producto INT NOT NULL REFERENCES productos_inventario(id_producto),
    cantidad NUMERIC(12, 2) NOT NULL CHECK (cantidad > 0),
    precio_unitario NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (precio_unitario >= 0)
);

CREATE TABLE IF NOT EXISTS movimientos_inventario (
    id_movimiento SERIAL PRIMARY KEY,
    id_producto INT NOT NULL REFERENCES productos_inventario(id_producto),
    tipo_movimiento VARCHAR(15) NOT NULL CHECK (tipo_movimiento IN ('RECIBO', 'ENTREGA')),
    referencia_folio VARCHAR(30) NOT NULL,
    cantidad NUMERIC(12, 2) NOT NULL CHECK (cantidad > 0),
    fecha_movimiento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
