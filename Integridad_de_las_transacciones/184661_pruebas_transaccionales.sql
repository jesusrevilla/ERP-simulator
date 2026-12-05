-- =====================================================================
-- Pruebas del Control Transaccional de Compras y Ventas (184661)
-- Basadas en tests/test_erp_comercial_cristian.py
-- Si alguna prueba falla, el script termina con error.
-- =====================================================================

-- Datos de prueba (se reinician en cada ejecución)
TRUNCATE commercial_audit, commercial_movements, commercial_sale_lines, commercial_sales,
         commercial_purchase_lines, commercial_purchases, commercial_customers,
         commercial_suppliers, commercial_products, commercial_users
RESTART IDENTITY CASCADE;

INSERT INTO commercial_users (email, role) VALUES ('admin@example.test', 'administrador');   -- id 1
INSERT INTO commercial_suppliers (name) VALUES ('Proveedor Demo');                          -- id 1
INSERT INTO commercial_customers (name) VALUES ('Cliente Demo');                            -- id 1
INSERT INTO commercial_products (sku, name, price_cents, cost_cents, stock, minimum_stock) VALUES
    ('ERP-001', 'Pieza',     12500, 7500, 10, 5),                                           -- id 1
    ('ERP-002', 'Sin Stock', 20000,    0,  0, 0);                                           -- id 2

INSERT INTO commercial_purchases (supplier_id, user_id) VALUES (1, 1);                      -- compra 1
INSERT INTO commercial_purchase_lines (purchase_id, product_id, quantity, unit_cost_cents) VALUES (1, 1, 8, 7500);

INSERT INTO commercial_sales (customer_id, user_id) VALUES (1, 1), (1, 1);                  -- ventas 1 y 2
INSERT INTO commercial_sale_lines (sale_id, product_id, quantity, unit_price_cents) VALUES
    (1, 1, 3, 12500),                                                                       -- venta 1: ERP-001 x3
    (2, 1, 3, 12500),                                                                       -- venta 2: ERP-001 x3
    (2, 2, 2, 20000);                                                                       -- venta 2: ERP-002 x2 (sin stock)

CREATE TEMP TABLE resultados (
    n         SERIAL,
    prueba    TEXT,
    esperado  TEXT,
    obtenido  TEXT,
    resultado TEXT
);

CREATE OR REPLACE FUNCTION pg_temp.registrar(p_prueba TEXT, p_esperado TEXT, p_obtenido TEXT)
RETURNS VOID LANGUAGE sql AS $$
    INSERT INTO resultados (prueba, esperado, obtenido, resultado)
    VALUES (p_prueba, p_esperado, p_obtenido,
            CASE WHEN p_esperado = p_obtenido THEN 'OK' ELSE 'FALLA' END);
$$;

-- P01. Confirmar compra suma el stock (10 + 8 = 18)
CALL sp_confirmar_compra(1, 1);
DO $$ BEGIN PERFORM pg_temp.registrar('P01 Confirmar compra suma stock', '18 Confirmada',
       (SELECT stock FROM commercial_products WHERE sku = 'ERP-001') || ' ' ||
       (SELECT status FROM commercial_purchases WHERE id = 1)); END $$;

-- P02. Confirmar dos veces la misma compra se rechaza y no duplica stock
DO $$
BEGIN
    CALL sp_confirmar_compra(1, 1);
    PERFORM pg_temp.registrar('P02 Doble confirmación de compra', 'RECHAZADA', 'ACEPTADA');
EXCEPTION WHEN others THEN
    PERFORM pg_temp.registrar('P02 Doble confirmación de compra', 'RECHAZADA',
            CASE WHEN (SELECT stock FROM commercial_products WHERE sku = 'ERP-001') = 18
                 THEN 'RECHAZADA' ELSE 'STOCK DUPLICADO' END);
END $$;

-- P03. Confirmar venta descuenta stock (18 - 3 = 15)
CALL sp_confirmar_venta(1, 1);
DO $$ BEGIN PERFORM pg_temp.registrar('P03 Confirmar venta resta stock', '15 Confirmada',
       (SELECT stock FROM commercial_products WHERE sku = 'ERP-001') || ' ' ||
       (SELECT status FROM commercial_sales WHERE id = 1)); END $$;

-- P04. Atomicidad: venta con un renglón sin existencias -> ROLLBACK de toda la venta
DO $$
BEGIN
    CALL sp_confirmar_venta(2, 1);
    PERFORM pg_temp.registrar('P04 Venta multilínea sin stock (ROLLBACK)', '15 Borrador 0', 'CONFIRMADA');
EXCEPTION WHEN others THEN
    RAISE NOTICE 'P04 rechazo esperado: %', SQLERRM;
    PERFORM pg_temp.registrar('P04 Venta multilínea sin stock (ROLLBACK)', '15 Borrador 0',
            (SELECT stock FROM commercial_products WHERE sku = 'ERP-001') || ' ' ||
            (SELECT status FROM commercial_sales WHERE id = 2) || ' ' ||
            (SELECT count(*) FROM commercial_movements WHERE document_type = 'VENTA' AND document_id = 2));
END $$;

-- P05. Cancelar venta reintegra el stock (15 + 3 = 18)
CALL sp_cancelar_venta(1, 1, 'Error de cliente');
DO $$ BEGIN PERFORM pg_temp.registrar('P05 Cancelar venta reintegra stock', '18 Cancelada',
       (SELECT stock FROM commercial_products WHERE sku = 'ERP-001') || ' ' ||
       (SELECT status FROM commercial_sales WHERE id = 1)); END $$;

-- P06. Cancelar dos veces se rechaza y solo existe un movimiento de CANCELACION
DO $$
BEGIN
    CALL sp_cancelar_venta(1, 1, 'Segundo intento');
    PERFORM pg_temp.registrar('P06 Doble cancelación', 'RECHAZADA 1', 'ACEPTADA');
EXCEPTION WHEN others THEN
    PERFORM pg_temp.registrar('P06 Doble cancelación', 'RECHAZADA 1',
            'RECHAZADA ' || (SELECT count(*) FROM commercial_movements WHERE movement_type = 'CANCELACION'));
END $$;

-- P07. Trigger: no se puede regresar una venta cancelada a Borrador
DO $$
BEGIN
    UPDATE commercial_sales SET status = 'Borrador' WHERE id = 1;
    PERFORM pg_temp.registrar('P07 Trigger de transición de estado', 'RECHAZADA', 'ACEPTADA');
EXCEPTION WHEN others THEN
    PERFORM pg_temp.registrar('P07 Trigger de transición de estado', 'RECHAZADA', 'RECHAZADA');
END $$;

-- P08. Trigger: los movimientos no se pueden borrar (bitácora inmutable)
DO $$
BEGIN
    DELETE FROM commercial_movements WHERE id = 1;
    PERFORM pg_temp.registrar('P08 Trigger de movimientos inmutables', 'RECHAZADA', 'ACEPTADA');
EXCEPTION WHEN others THEN
    PERFORM pg_temp.registrar('P08 Trigger de movimientos inmutables', 'RECHAZADA', 'RECHAZADA');
END $$;

-- P09. CHECK: el stock no puede quedar negativo
DO $$
BEGIN
    UPDATE commercial_products SET stock = -1 WHERE sku = 'ERP-001';
    PERFORM pg_temp.registrar('P09 CHECK stock no negativo', 'RECHAZADA', 'ACEPTADA');
EXCEPTION WHEN check_violation THEN
    PERFORM pg_temp.registrar('P09 CHECK stock no negativo', 'RECHAZADA', 'RECHAZADA');
END $$;

-- P10. FOREIGN KEY: no se puede vender un producto inexistente
DO $$
BEGIN
    INSERT INTO commercial_sale_lines (sale_id, product_id, quantity, unit_price_cents) VALUES (2, 999, 1, 100);
    PERFORM pg_temp.registrar('P10 FK producto inexistente', 'RECHAZADA', 'ACEPTADA');
EXCEPTION WHEN foreign_key_violation THEN
    PERFORM pg_temp.registrar('P10 FK producto inexistente', 'RECHAZADA', 'RECHAZADA');
END $$;

-- P11. Vista de stock crítico: solo ERP-002 (stock 0 <= mínimo 0)
DO $$ BEGIN PERFORM pg_temp.registrar('P11 Vista vw_stock_critico', 'ERP-002',
       (SELECT string_agg(sku, ',' ORDER BY sku) FROM vw_stock_critico)); END $$;

-- P12. Vista de documentos pendientes: solo la venta 2 sigue en Borrador
DO $$ BEGIN PERFORM pg_temp.registrar('P12 Vista vw_documentos_pendientes', 'VENTA 2',
       (SELECT string_agg(tipo || ' ' || id, ',') FROM vw_documentos_pendientes)); END $$;

-- Resultados
\echo
\echo '=== Resultados de las pruebas ==='
SELECT n, prueba, esperado, obtenido, resultado FROM resultados ORDER BY n;

DO $$
DECLARE
    v_fallas INTEGER;
BEGIN
    SELECT count(*) INTO v_fallas FROM resultados WHERE resultado <> 'OK';
    IF v_fallas > 0 THEN
        RAISE EXCEPTION '% prueba(s) fallaron', v_fallas;
    END IF;
    RAISE NOTICE 'Todas las pruebas pasaron (% de %)',
        (SELECT count(*) FROM resultados), (SELECT count(*) FROM resultados);
END $$;
