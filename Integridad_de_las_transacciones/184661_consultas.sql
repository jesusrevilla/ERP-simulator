-- =====================================================================
-- Consultas SQL para los agentes (184661)
-- =====================================================================

\echo '=== C01. Stock crítico (alerta de reabastecimiento) ==='
SELECT * FROM vw_stock_critico ORDER BY sku;

\echo '=== C02. Documentos pendientes de confirmar ==='
SELECT tipo, id, renglones, (total_cents / 100.0)::numeric(12,2) AS total
FROM vw_documentos_pendientes
ORDER BY tipo, id;

\echo '=== C03. Movimientos generados por cada documento (auditoría) ==='
SELECT m.document_type, m.document_id, p.sku, m.movement_type, m.quantity_delta, m.reason
FROM commercial_movements m
JOIN commercial_products p ON p.id = m.product_id
ORDER BY m.id;

\echo '=== C04. Kardex de ERP-001 (saldo acumulado por movimiento) ==='
SELECT m.id, m.movement_type, m.quantity_delta,
       sum(m.quantity_delta) OVER (ORDER BY m.id) AS saldo_movimientos
FROM commercial_movements m
JOIN commercial_products p ON p.id = m.product_id
WHERE p.sku = 'ERP-001'
ORDER BY m.id;

\echo '=== C05. Ventas por producto y estado ==='
SELECT p.sku, s.status, count(DISTINCT s.id) AS ventas, sum(l.quantity) AS unidades,
       (sum(l.quantity * l.unit_price_cents) / 100.0)::numeric(12,2) AS importe
FROM commercial_sale_lines l
JOIN commercial_sales s    ON s.id = l.sale_id
JOIN commercial_products p ON p.id = l.product_id
GROUP BY p.sku, s.status
ORDER BY p.sku, s.status;

\echo '=== C06. Ventas que no se pueden surtir con el stock actual ==='
SELECT s.id AS venta, p.sku, l.quantity AS solicitado, p.stock AS disponible,
       l.quantity - p.stock AS faltante
FROM commercial_sales s
JOIN commercial_sale_lines l ON l.sale_id = s.id
JOIN commercial_products p   ON p.id = l.product_id
WHERE s.status = 'Borrador' AND p.stock < l.quantity
ORDER BY s.id, p.sku;

\echo '=== C07. Bitácora de auditoría ==='
SELECT a.id, u.email, a.action, a.entity, a.entity_id, a.details
FROM commercial_audit a
JOIN commercial_users u ON u.id = a.user_id
ORDER BY a.id;

\echo '=== C08. Conciliación: stock actual vs. suma de movimientos ==='
SELECT p.sku, p.stock AS stock_actual,
       COALESCE(sum(m.quantity_delta), 0) AS suma_movimientos,
       p.stock - COALESCE(sum(m.quantity_delta), 0) AS stock_inicial_sin_movimiento
FROM commercial_products p
LEFT JOIN commercial_movements m ON m.product_id = p.id
GROUP BY p.sku, p.stock
ORDER BY p.sku;
