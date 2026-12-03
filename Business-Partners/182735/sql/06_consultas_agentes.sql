-- =====================================================================
-- 06_consultas_agentes.sql - Consultas que usan los agentes inteligentes
-- Autor: Diego (INFERNUSRT23) - 182735
-- ---------------------------------------------------------------------
-- Formato por consulta:  Agente -> Pregunta -> Decisión soportada
-- =====================================================================
SET search_path TO bp, public;
\pset null '-'

-- Q1 ------------------------------------------------------------------
-- Agente:   Ventas / Validador de pedidos
-- Pregunta: ¿Puedo aceptar un pedido de $2,500 de BP-C-001?
-- Decisión: Crear el pedido o pedir autorización de crédito.
\echo '== Q1. Elegibilidad de un pedido de venta (prueba BP-01)'
SELECT * FROM bp.fn_check_partner_eligibility('BP-C-001', 'SALES_ORDER', 2500, 'MXN');

-- Q2 ------------------------------------------------------------------
-- Agente:   MRP / Compras
-- Pregunta: Necesito 23 SSD para dentro de 30 días, ¿a quién y cuánto pido?
-- Decisión: Generar orden de compra automática con el proveedor correcto.
\echo '== Q2. Sugerencia de compra para el MRP (preferente bloqueado -> alternativo)'
SELECT card_code, suggested_qty, release_date, expected_delivery, total_amount, currency_code, selection_reason
FROM bp.fn_suggest_purchase('SSD-1TB', 23, CURRENT_DATE + 30);

-- Q3 ------------------------------------------------------------------
-- Agente:   Planeación MRP
-- Pregunta: ¿Qué artículos dependen de un solo proveedor o ya no tienen abasto?
-- Decisión: Dar de alta proveedores alternos / priorizar compras.
\echo '== Q3. Riesgo de abastecimiento por artículo'
SELECT item_code, suppliers_total, suppliers_eligible, preferred_supplier, preferred_available, sourcing_risk
FROM bp.vw_item_sourcing
ORDER BY CASE sourcing_risk WHEN 'SIN_ABASTO' THEN 1 WHEN 'FUENTE_UNICA' THEN 2 ELSE 3 END, item_code;

-- Q4 ------------------------------------------------------------------
-- Agente:   Compras (evaluación de proveedores)
-- Pregunta: ¿Qué proveedores cumplen mejor en tiempo y calidad?
-- Decisión: Cambiar proveedor preferente o renegociar acuerdo.
\echo '== Q4. Ranking de proveedores (puntualidad 60% + calidad CoA 40%)'
SELECT RANK() OVER (ORDER BY supplier_score DESC) AS ranking,
       card_code, card_name, received_pos, on_time_pct, avg_delay_days,
       coa_approval_pct, pending_coa, supplier_score, is_blocked
FROM bp.vw_supplier_scorecard
ORDER BY ranking;

-- Q5 ------------------------------------------------------------------
-- Agente:   Finanzas / Crédito y cobranza
-- Pregunta: ¿Qué clientes están cerca o por encima de su límite?
-- Decisión: Bloquear ventas, pedir anticipo o ampliar límite.
\echo '== Q5. Clientes con uso de crédito >= 80%'
SELECT card_code, card_name, credit_limit, exposure, available_credit, pct_used
FROM bp.vw_customer_credit_exposure
WHERE pct_used >= 80
ORDER BY pct_used DESC;

-- Q6 ------------------------------------------------------------------
-- Agente:   Logística / Seguimiento de pedidos (BP-CUST-03)
-- Pregunta: ¿Qué pedidos de cliente están vencidos o por vencer?
-- Decisión: Priorizar producción/envío y avisar al cliente.
\echo '== Q6. Pedidos abiertos por riesgo de entrega'
SELECT customer_order_id, card_name, order_status, delivery_window_start, delivery_window_end,
       days_to_window_end, delivery_risk, total_amount
FROM bp.vw_open_orders_delivery
ORDER BY days_to_window_end;

-- Q7 ------------------------------------------------------------------
-- Agente:   Calidad / Almacén (BP-SUPP-03)
-- Pregunta: ¿Qué lotes no se pueden consumir por falta de CoA aprobado?
-- Decisión: Retener material y solicitar certificado al proveedor.
\echo '== Q7. Lotes retenidos por CoA'
SELECT card_code, card_name, item_code, lot_number, coa_status, days_waiting
FROM bp.vw_lots_on_hold
ORDER BY coa_status, days_waiting DESC;

-- Q8 ------------------------------------------------------------------
-- Agente:   Producción (BP-CUST-02)
-- Pregunta: ¿Con qué empaque debo surtir cada línea de pedido abierta?
-- Decisión: Heredar especificaciones del cliente a la orden de producción.
\echo '== Q8. Líneas abiertas con especificación de empaque del cliente'
SELECT l.customer_order_id, o.card_code, l.item_code, l.quantity,
       s.packaging_type, s.units_per_package,
       CEIL(l.quantity::NUMERIC / s.units_per_package) AS packages_needed,
       s.labeling
FROM bp.customer_order_lines l
JOIN bp.customer_orders o USING (customer_order_id)
LEFT JOIN bp.customer_packaging_specs s
       ON s.card_code = o.card_code AND s.item_code = l.item_code
WHERE o.order_status IN ('OPEN', 'IN_PRODUCTION')
ORDER BY l.customer_order_id, l.line_no;

-- Q9 ------------------------------------------------------------------
-- Agente:   Auditoría / Integridad de transacciones
-- Pregunta: ¿Quién bloqueó o modificó socios y qué cambió?
-- Decisión: Explicar decisiones y detectar cambios no autorizados.
\echo '== Q9. Cambios auditados en socios (bloqueos, estatus, crédito)'
SELECT changed_at::TIMESTAMP(0) AS changed_at, record_key, changed_by,
       old_data ->> 'status'            AS status_before,
       new_data ->> 'status'            AS status_after,
       new_data ->> 'blocked_purchases' AS blocked_purchases,
       new_data ->> 'block_reason'      AS block_reason
FROM bp.audit_log
WHERE table_name = 'business_partners' AND operation = 'UPDATE'
ORDER BY changed_at DESC;

-- Q10 -----------------------------------------------------------------
-- Agente:   Supervisor de agentes
-- Pregunta: ¿Cuántos documentos se rechazaron por socio y por qué?
-- Decisión: Detectar socios problemáticos y reglas que más bloquean.
\echo '== Q10. Bitácora de decisiones (documentos permitidos / rechazados)'
SELECT card_code, doc_type, decision, COUNT(*) AS total, MAX(reason) AS last_reason
FROM bp.document_attempts
GROUP BY card_code, doc_type, decision
ORDER BY decision DESC, total DESC;

-- Q11 -----------------------------------------------------------------
-- Agente:   MRP (integración con public.mrp_recommendations)
-- Pregunta: ¿Qué recomendaciones del MRP se pueden convertir en OC?
\echo '== Q11. Recomendaciones del MRP validadas contra el CardCode (si existen)'
SELECT to_regclass('bp.vw_mrp_recommendations_validated') IS NOT NULL AS integracion_disponible \gset
\if :integracion_disponible
    SELECT recommendation_id, item_code, supplier_code, suggested_quantity, status,
           can_convert, validation_message
    FROM bp.vw_mrp_recommendations_validated
    ORDER BY recommendation_id;
\else
    \echo 'Integración MRP no cargada (ejecuta 00 y 05).'
\endif

-- Q12 -----------------------------------------------------------------
-- Optimización: el índice parcial ix_so_card_open (con INCLUDE) cubre el
-- cálculo de pedidos abiertos que la regla de crédito ejecuta en CADA
-- línea de pedido. Se desactiva seqscan solo para evidenciar el plan
-- (con pocos datos PostgreSQL preferiría leer la tabla completa).
\echo '== Q12. Plan de ejecución de la consulta de crédito (usa ix_so_card_open)'
SET enable_seqscan = off;
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF)
SELECT COALESCE(SUM(total_amount), 0)
FROM bp.customer_orders
WHERE card_code = 'BP-C-002' AND order_status IN ('OPEN', 'IN_PRODUCTION');
RESET enable_seqscan;
