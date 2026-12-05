-- Consultas, vista y procedimientos almacenados para Recibos y Entregas
-- Matrícula: 179019 | Proyecto: ERP-simulator

-- Vista de trazabilidad de entradas (recibos), salidas (entregas) y stock por producto
CREATE OR REPLACE VIEW vw_trazabilidad_recibos_entregas AS
SELECT
    p.id_producto,
    p.sku,
    p.nombre_producto,
    p.stock_actual,
    COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'RECIBO' THEN m.cantidad ELSE 0 END), 0) AS total_recibido,
    COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'ENTREGA' THEN m.cantidad ELSE 0 END), 0) AS total_entregado
FROM productos_inventario p
LEFT JOIN movimientos_inventario m ON p.id_producto = m.id_producto
GROUP BY p.id_producto, p.sku, p.nombre_producto, p.stock_actual
ORDER BY p.sku;

-- Procedimiento para registrar un recibo de mercancía, actualizar stock y recalcular costo promedio
CREATE OR REPLACE PROCEDURE sp_registrar_recibo(
    p_folio VARCHAR,
    p_codigo_socio VARCHAR,
    p_sku VARCHAR,
    p_cantidad NUMERIC,
    p_costo_unitario NUMERIC,
    p_almacen VARCHAR DEFAULT 'ALM-PRINCIPAL'
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_id_socio INT;
    v_id_producto INT;
    v_id_recibo INT;
    v_stock_anterior NUMERIC;
    v_costo_anterior NUMERIC;
    v_nuevo_costo NUMERIC;
BEGIN
    IF p_cantidad <= 0 OR p_costo_unitario < 0 THEN
        RAISE EXCEPTION 'Cantidad y costo deben ser valores válidos para el recibo %', p_folio;
    END IF;

    SELECT id_socio INTO v_id_socio
    FROM socios_negocio
    WHERE codigo_socio = p_codigo_socio AND tipo_socio = 'PROVEEDOR' AND activo = TRUE;

    IF v_id_socio IS NULL THEN
        RAISE EXCEPTION 'Proveedor % no encontrado o inactivo', p_codigo_socio;
    END IF;

    SELECT id_producto, stock_actual, costo_promedio
    INTO v_id_producto, v_stock_anterior, v_costo_anterior
    FROM productos_inventario
    WHERE sku = p_sku;

    IF v_id_producto IS NULL THEN
        RAISE EXCEPTION 'Producto con SKU % no encontrado', p_sku;
    END IF;

    INSERT INTO recibos_mercancia (folio_recibo, id_proveedor, almacen, estado)
    VALUES (p_folio, v_id_socio, p_almacen, 'REGISTRADO')
    RETURNING id_recibo INTO v_id_recibo;

    INSERT INTO detalle_recibos_mercancia (id_recibo, id_producto, cantidad, costo_unitario)
    VALUES (v_id_recibo, v_id_producto, p_cantidad, p_costo_unitario);

    IF (v_stock_anterior + p_cantidad) > 0 THEN
        v_nuevo_costo := ((v_stock_anterior * v_costo_anterior) + (p_cantidad * p_costo_unitario)) / (v_stock_anterior + p_cantidad);
    ELSE
        v_nuevo_costo := p_costo_unitario;
    END IF;

    UPDATE productos_inventario
    SET stock_actual = stock_actual + p_cantidad,
        costo_promedio = ROUND(v_nuevo_costo, 2)
    WHERE id_producto = v_id_producto;

    INSERT INTO movimientos_inventario (id_producto, tipo_movimiento, referencia_folio, cantidad)
    VALUES (v_id_producto, 'RECIBO', p_folio, p_cantidad);
END;
$$;

-- Procedimiento para registrar una entrega de mercancía validando disponibilidad de stock
CREATE OR REPLACE PROCEDURE sp_registrar_entrega(
    p_folio VARCHAR,
    p_codigo_socio VARCHAR,
    p_sku VARCHAR,
    p_cantidad NUMERIC,
    p_precio_unitario NUMERIC DEFAULT 0,
    p_almacen VARCHAR DEFAULT 'ALM-PRINCIPAL'
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_id_socio INT;
    v_id_producto INT;
    v_stock_actual NUMERIC;
    v_id_entrega INT;
BEGIN
    IF p_cantidad <= 0 OR p_precio_unitario < 0 THEN
        RAISE EXCEPTION 'Cantidad y precio deben ser válidos para la entrega %', p_folio;
    END IF;

    SELECT id_socio INTO v_id_socio
    FROM socios_negocio
    WHERE codigo_socio = p_codigo_socio AND tipo_socio = 'CLIENTE' AND activo = TRUE;

    IF v_id_socio IS NULL THEN
        RAISE EXCEPTION 'Cliente % no encontrado o inactivo', p_codigo_socio;
    END IF;

    SELECT id_producto, stock_actual
    INTO v_id_producto, v_stock_actual
    FROM productos_inventario
    WHERE sku = p_sku;

    IF v_id_producto IS NULL THEN
        RAISE EXCEPTION 'Producto con SKU % no encontrado', p_sku;
    END IF;

    IF v_stock_actual < p_cantidad THEN
        RAISE EXCEPTION 'Stock insuficiente para SKU %: disponible %, solicitado %', p_sku, v_stock_actual, p_cantidad;
    END IF;

    INSERT INTO entregas_mercancia (folio_entrega, id_cliente, almacen, estado)
    VALUES (p_folio, v_id_socio, p_almacen, 'REGISTRADA')
    RETURNING id_entrega INTO v_id_entrega;

    INSERT INTO detalle_entregas_mercancia (id_entrega, id_producto, cantidad, precio_unitario)
    VALUES (v_id_entrega, v_id_producto, p_cantidad, p_precio_unitario);

    UPDATE productos_inventario
    SET stock_actual = stock_actual - p_cantidad
    WHERE id_producto = v_id_producto;

    INSERT INTO movimientos_inventario (id_producto, tipo_movimiento, referencia_folio, cantidad)
    VALUES (v_id_producto, 'ENTREGA', p_folio, p_cantidad);
END;
$$;

-- Consulta de historial consolidado de recibos y entregas por socio de negocio
SELECT
    sn.codigo_socio,
    sn.nombre_razon_social,
    'RECIBO' AS tipo_operacion,
    rm.folio_recibo AS folio,
    rm.fecha_recibo AS fecha,
    rm.estado
FROM recibos_mercancia rm
JOIN socios_negocio sn ON rm.id_proveedor = sn.id_socio

UNION ALL

SELECT
    sn.codigo_socio,
    sn.nombre_razon_social,
    'ENTREGA' AS tipo_operacion,
    em.folio_entrega AS folio,
    em.fecha_entrega AS fecha,
    em.estado
FROM entregas_mercancia em
JOIN socios_negocio sn ON em.id_cliente = sn.id_socio
ORDER BY fecha DESC;
