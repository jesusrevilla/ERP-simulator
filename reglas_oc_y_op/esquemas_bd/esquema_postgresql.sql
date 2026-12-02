-- Tablas, vistas, procedimientos y triggers del modulo de Reglas de
-- Orden de Compra (OC) y Orden de Produccion (OP) en PostgreSQL.
-- Matricula: 183433
--
-- Uso: psql -h localhost -U erp -d erpdb -f reglas_oc_y_op/esquemas_bd/esquema_postgresql.sql
--
-- Todo vive en el esquema oc_op para no chocar con las tablas de sql/init.sql.
-- El script se puede ejecutar varias veces sin perder datos.

CREATE SCHEMA IF NOT EXISTS oc_op;
SET search_path TO oc_op;

-- =========================================================================
-- TABLAS
-- =========================================================================

CREATE TABLE IF NOT EXISTS proveedores (
    id      VARCHAR(8)   PRIMARY KEY CHECK (id ~ '^PROV-[0-9]{3}$'),
    nombre  VARCHAR(100) NOT NULL UNIQUE,
    activo  BOOLEAN      NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS materiales (
    id               VARCHAR(7)    PRIMARY KEY CHECK (id ~ '^MP-[0-9]{2,4}$'),
    descripcion      VARCHAR(100)  NOT NULL UNIQUE,
    unidad_medida    VARCHAR(4)    NOT NULL CHECK (unidad_medida IN ('PZA', 'KG', 'LT', 'MT', 'CAJA')),
    stock_fisico     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (stock_fisico >= 0),
    stock_reservado  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (stock_reservado >= 0),
    stock_transito   NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (stock_transito >= 0),
    punto_reorden    NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (punto_reorden >= 0),
    CONSTRAINT ck_reservado_no_excede_fisico CHECK (stock_reservado <= stock_fisico)
);

CREATE TABLE IF NOT EXISTS productos_terminados (
    id            VARCHAR(7)    PRIMARY KEY CHECK (id ~ '^PT-[0-9]{2,4}$'),
    descripcion   VARCHAR(100)  NOT NULL UNIQUE,
    stock_fisico  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (stock_fisico >= 0),
    bom_vigente   BOOLEAN       NOT NULL DEFAULT TRUE
);

-- Lista de materiales (BOM): que materiales y cuanto lleva cada producto
CREATE TABLE IF NOT EXISTS bom (
    producto_id         VARCHAR(7)    NOT NULL REFERENCES productos_terminados(id),
    material_id         VARCHAR(7)    NOT NULL REFERENCES materiales(id),
    cantidad_requerida  NUMERIC(12,2) NOT NULL CHECK (cantidad_requerida > 0),
    PRIMARY KEY (producto_id, material_id)
);

CREATE TABLE IF NOT EXISTS ordenes_compra (
    id              VARCHAR(6)  PRIMARY KEY CHECK (id ~ '^OC-[0-9]{3}$'),
    proveedor_id    VARCHAR(8)  NOT NULL REFERENCES proveedores(id),
    fecha_creacion  TIMESTAMP   NOT NULL DEFAULT now(),
    estado          VARCHAR(25) NOT NULL DEFAULT 'Pendiente'
                    CHECK (estado IN ('Pendiente', 'Parcialmente Recibida', 'Recibida', 'Pagada', 'Cancelada'))
);

CREATE TABLE IF NOT EXISTS ordenes_compra_detalle (
    oc_id              VARCHAR(6)    NOT NULL REFERENCES ordenes_compra(id),
    material_id        VARCHAR(7)    NOT NULL REFERENCES materiales(id),
    cantidad           NUMERIC(12,2) NOT NULL CHECK (cantidad > 0),
    cantidad_recibida  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (cantidad_recibida >= 0),
    precio_unitario    NUMERIC(12,2) NOT NULL CHECK (precio_unitario >= 0),
    PRIMARY KEY (oc_id, material_id),
    CONSTRAINT ck_recibido_no_excede_pedido CHECK (cantidad_recibida <= cantidad)
);

CREATE TABLE IF NOT EXISTS ordenes_produccion (
    id                   VARCHAR(6)    PRIMARY KEY CHECK (id ~ '^OP-[0-9]{3}$'),
    producto_id          VARCHAR(7)    NOT NULL REFERENCES productos_terminados(id),
    cantidad_a_fabricar  NUMERIC(12,2) NOT NULL CHECK (cantidad_a_fabricar > 0),
    estado               VARCHAR(12)   NOT NULL DEFAULT 'Planeada'
                         CHECK (estado IN ('Planeada', 'En Proceso', 'Completada', 'Cancelada'))
);

CREATE TABLE IF NOT EXISTS ordenes_produccion_detalle (
    op_id               VARCHAR(6)    NOT NULL REFERENCES ordenes_produccion(id),
    material_id         VARCHAR(7)    NOT NULL REFERENCES materiales(id),
    cantidad_requerida  NUMERIC(12,2) NOT NULL CHECK (cantidad_requerida > 0),
    cantidad_consumida  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (cantidad_consumida >= 0),
    PRIMARY KEY (op_id, material_id)
);

-- =========================================================================
-- INDICES
-- =========================================================================

CREATE INDEX IF NOT EXISTS ix_oc_proveedor_estado ON ordenes_compra (proveedor_id, estado);
CREATE INDEX IF NOT EXISTS ix_op_producto_estado  ON ordenes_produccion (producto_id, estado);
CREATE INDEX IF NOT EXISTS ix_bom_material        ON bom (material_id);
-- Indice parcial: solo las OC abiertas, que son las que consulta el agente
CREATE INDEX IF NOT EXISTS ix_oc_abiertas         ON ordenes_compra (fecha_creacion)
    WHERE estado IN ('Pendiente', 'Parcialmente Recibida');

-- =========================================================================
-- TRIGGERS (reglas de integridad)
-- =========================================================================

-- Toda OC debe tener asociado un proveedor activo
CREATE OR REPLACE FUNCTION fn_oc_proveedor_activo() RETURNS trigger AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM proveedores WHERE id = NEW.proveedor_id AND activo) THEN
        RAISE EXCEPTION 'La OC % requiere un proveedor activo (%)', NEW.id, NEW.proveedor_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SET search_path = oc_op;

DROP TRIGGER IF EXISTS trg_oc_proveedor_activo ON ordenes_compra;
CREATE TRIGGER trg_oc_proveedor_activo
    BEFORE INSERT OR UPDATE OF proveedor_id ON ordenes_compra
    FOR EACH ROW EXECUTE FUNCTION fn_oc_proveedor_activo();

-- Una OC Pagada o Cancelada no admite cambios en sus lineas de detalle
CREATE OR REPLACE FUNCTION fn_oc_detalle_inmutable() RETURNS trigger AS $$
DECLARE
    v_estado VARCHAR(25);
BEGIN
    SELECT estado INTO v_estado FROM ordenes_compra WHERE id = COALESCE(NEW.oc_id, OLD.oc_id);
    IF v_estado IN ('Pagada', 'Cancelada') THEN
        RAISE EXCEPTION 'La OC % esta % y sus lineas no se pueden modificar',
            COALESCE(NEW.oc_id, OLD.oc_id), v_estado;
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql SET search_path = oc_op;

DROP TRIGGER IF EXISTS trg_oc_detalle_inmutable ON ordenes_compra_detalle;
CREATE TRIGGER trg_oc_detalle_inmutable
    BEFORE INSERT OR UPDATE OR DELETE ON ordenes_compra_detalle
    FOR EACH ROW EXECUTE FUNCTION fn_oc_detalle_inmutable();

-- Toda OP debe tener un BOM vigente
CREATE OR REPLACE FUNCTION fn_op_requiere_bom() RETURNS trigger AS $$
BEGIN
    IF NOT EXISTS (SELECT 1
                   FROM productos_terminados pt
                   JOIN bom b ON b.producto_id = pt.id
                   WHERE pt.id = NEW.producto_id AND pt.bom_vigente) THEN
        RAISE EXCEPTION 'La OP % requiere un BOM vigente para %', NEW.id, NEW.producto_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SET search_path = oc_op;

DROP TRIGGER IF EXISTS trg_op_requiere_bom ON ordenes_produccion;
CREATE TRIGGER trg_op_requiere_bom
    BEFORE INSERT ON ordenes_produccion
    FOR EACH ROW EXECUTE FUNCTION fn_op_requiere_bom();

-- =========================================================================
-- PROCEDIMIENTOS (cada CALL es una sola transaccion: todo o nada)
-- =========================================================================

-- Recepcion de OC: suma lo recibido, entra al inventario y actualiza el estado
CREATE OR REPLACE PROCEDURE sp_recibir_oc(p_oc VARCHAR, p_material VARCHAR, p_cantidad NUMERIC)
LANGUAGE plpgsql SET search_path = oc_op AS $$
BEGIN
    IF (SELECT estado FROM ordenes_compra WHERE id = p_oc)
       NOT IN ('Pendiente', 'Parcialmente Recibida') THEN
        RAISE EXCEPTION 'La OC % no esta abierta para recepcion', p_oc;
    END IF;

    UPDATE ordenes_compra_detalle
       SET cantidad_recibida = cantidad_recibida + p_cantidad
     WHERE oc_id = p_oc AND material_id = p_material;

    UPDATE materiales SET stock_fisico = stock_fisico + p_cantidad WHERE id = p_material;

    UPDATE ordenes_compra
       SET estado = CASE WHEN EXISTS (SELECT 1 FROM ordenes_compra_detalle
                                      WHERE oc_id = p_oc AND cantidad_recibida < cantidad)
                         THEN 'Parcialmente Recibida' ELSE 'Recibida' END
     WHERE id = p_oc;
END;
$$;

-- Pago de OC: solo si los articulos ya fueron recibidos
CREATE OR REPLACE PROCEDURE sp_pagar_oc(p_oc VARCHAR)
LANGUAGE plpgsql SET search_path = oc_op AS $$
BEGIN
    IF (SELECT estado FROM ordenes_compra WHERE id = p_oc) <> 'Recibida' THEN
        RAISE EXCEPTION 'La OC % no se puede pagar: aun no esta Recibida', p_oc;
    END IF;
    UPDATE ordenes_compra SET estado = 'Pagada' WHERE id = p_oc;
END;
$$;

-- Liberar OP: pasa a En Proceso solo si hay stock libre; lo mueve a reservado
CREATE OR REPLACE PROCEDURE sp_liberar_op(p_op VARCHAR)
LANGUAGE plpgsql SET search_path = oc_op AS $$
DECLARE
    v_faltante VARCHAR;
BEGIN
    IF (SELECT estado FROM ordenes_produccion WHERE id = p_op) <> 'Planeada' THEN
        RAISE EXCEPTION 'Solo una OP Planeada puede pasar a En Proceso';
    END IF;

    SELECT d.material_id INTO v_faltante
      FROM ordenes_produccion_detalle d
      JOIN materiales m ON m.id = d.material_id
     WHERE d.op_id = p_op AND m.stock_fisico - m.stock_reservado < d.cantidad_requerida
     LIMIT 1;
    IF v_faltante IS NOT NULL THEN
        RAISE EXCEPTION 'Stock insuficiente de % para la OP %', v_faltante, p_op;
    END IF;

    UPDATE materiales m
       SET stock_reservado = m.stock_reservado + d.cantidad_requerida
      FROM ordenes_produccion_detalle d
     WHERE d.op_id = p_op AND d.material_id = m.id;

    UPDATE ordenes_produccion SET estado = 'En Proceso' WHERE id = p_op;
END;
$$;

-- Completar OP: consume lo reservado y da entrada al producto terminado
CREATE OR REPLACE PROCEDURE sp_completar_op(p_op VARCHAR)
LANGUAGE plpgsql SET search_path = oc_op AS $$
BEGIN
    IF (SELECT estado FROM ordenes_produccion WHERE id = p_op) <> 'En Proceso' THEN
        RAISE EXCEPTION 'Solo una OP En Proceso se puede completar';
    END IF;

    UPDATE materiales m
       SET stock_fisico    = m.stock_fisico    - d.cantidad_requerida,
           stock_reservado = m.stock_reservado - d.cantidad_requerida
      FROM ordenes_produccion_detalle d
     WHERE d.op_id = p_op AND d.material_id = m.id;

    UPDATE ordenes_produccion_detalle SET cantidad_consumida = cantidad_requerida WHERE op_id = p_op;

    UPDATE productos_terminados pt
       SET stock_fisico = pt.stock_fisico + op.cantidad_a_fabricar
      FROM ordenes_produccion op
     WHERE op.id = p_op AND op.producto_id = pt.id;

    UPDATE ordenes_produccion SET estado = 'Completada' WHERE id = p_op;
END;
$$;

-- =========================================================================
-- VISTAS (consultas que usan los agentes)
-- =========================================================================

-- Inventario critico: disponible por debajo del punto de reorden
CREATE OR REPLACE VIEW v_inventario_critico AS
SELECT id AS material_id,
       descripcion,
       stock_fisico - stock_reservado + stock_transito                 AS disponible,
       punto_reorden,
       punto_reorden - (stock_fisico - stock_reservado + stock_transito) AS faltante
  FROM materiales
 WHERE stock_fisico - stock_reservado + stock_transito < punto_reorden;

-- Ordenes de compra pendientes con su avance de recepcion
CREATE OR REPLACE VIEW v_ordenes_compra_pendientes AS
SELECT oc.id AS oc_id, oc.estado, p.nombre AS proveedor, d.material_id,
       d.cantidad AS pedida, d.cantidad_recibida AS recibida
  FROM ordenes_compra oc
  JOIN proveedores p              ON p.id = oc.proveedor_id
  JOIN ordenes_compra_detalle d   ON d.oc_id = oc.id
 WHERE oc.estado IN ('Pendiente', 'Parcialmente Recibida');

-- Proveedores con mayor cumplimiento: porcentaje recibido sobre lo pedido
CREATE OR REPLACE VIEW v_cumplimiento_proveedores AS
SELECT p.id AS proveedor_id, p.nombre,
       ROUND(100.0 * SUM(d.cantidad_recibida) / SUM(d.cantidad), 1) AS cumplimiento_pct
  FROM proveedores p
  JOIN ordenes_compra oc          ON oc.proveedor_id = p.id
  JOIN ordenes_compra_detalle d   ON d.oc_id = oc.id
 WHERE oc.estado <> 'Cancelada'
 GROUP BY p.id, p.nombre;

-- =========================================================================
-- DATOS DE EJEMPLO
-- =========================================================================

INSERT INTO proveedores VALUES ('PROV-001', 'Aceros del Norte', TRUE) ON CONFLICT DO NOTHING;

INSERT INTO materiales (id, descripcion, unidad_medida, stock_fisico, stock_reservado, punto_reorden) VALUES
    ('MP-50', 'Lamina de acero 1.2mm', 'PZA', 90, 10, 120),
    ('MP-51', 'Tornilleria M6',        'CAJA', 40,  0,  20)
ON CONFLICT DO NOTHING;

INSERT INTO productos_terminados (id, descripcion) VALUES ('PT-100', 'Gabinete metalico') ON CONFLICT DO NOTHING;

INSERT INTO bom VALUES ('PT-100', 'MP-50', 4), ('PT-100', 'MP-51', 1) ON CONFLICT DO NOTHING;

INSERT INTO ordenes_compra (id, proveedor_id) VALUES ('OC-001', 'PROV-001') ON CONFLICT DO NOTHING;
INSERT INTO ordenes_compra_detalle (oc_id, material_id, cantidad, precio_unitario)
SELECT 'OC-001', 'MP-50', 150, 180.50
 WHERE NOT EXISTS (SELECT 1 FROM ordenes_compra_detalle WHERE oc_id = 'OC-001');

INSERT INTO ordenes_produccion (id, producto_id, cantidad_a_fabricar) VALUES ('OP-100', 'PT-100', 10) ON CONFLICT DO NOTHING;
INSERT INTO ordenes_produccion_detalle (op_id, material_id, cantidad_requerida) VALUES
    ('OP-100', 'MP-50', 40),
    ('OP-100', 'MP-51', 10)
ON CONFLICT DO NOTHING;

-- =========================================================================
-- CONSULTAS PARA LOS AGENTES
-- =========================================================================

-- Inventarios criticos -> decision: generar orden de compra automatica
SELECT * FROM v_inventario_critico;

-- Ordenes pendientes -> decision: dar seguimiento o escalar al proveedor
SELECT * FROM v_ordenes_compra_pendientes;

-- Proveedores con mayor cumplimiento -> decision: a quien asignar la siguiente OC
SELECT * FROM v_cumplimiento_proveedores ORDER BY cumplimiento_pct DESC;

-- Explosion de materiales: lo que se necesita para fabricar 10 PT-100
SELECT b.material_id, b.cantidad_requerida * 10 AS necesaria,
       m.stock_fisico - m.stock_reservado AS disponible
  FROM bom b
  JOIN materiales m ON m.id = b.material_id
 WHERE b.producto_id = 'PT-100';
