-- =====================================================================
-- Consultas PostgreSQL del ItemMaster Guardian - 185348
-- =====================================================================

-- Q1. Estado de cada artículo frente a sus umbrales (lo que evalúa el monitor)
SELECT i.SKU, i.LifecycleStatus, i.QualityHold,
       COALESCE(SUM(s.QuantityAvailable), 0) AS stock,
       i.SafetyStock, i.ReorderPoint, i.EarlyWarningThreshold,
       CASE WHEN COALESCE(SUM(s.QuantityAvailable), 0) = 0 THEN 'CERO'
            WHEN COALESCE(SUM(s.QuantityAvailable), 0) <= i.SafetyStock THEN 'BAJO_SAFETY'
            WHEN COALESCE(SUM(s.QuantityAvailable), 0) <= i.ReorderPoint THEN 'REORDEN'
            WHEN COALESCE(SUM(s.QuantityAvailable), 0) <= i.EarlyWarningThreshold THEN 'ALERTA_TEMPRANA'
            ELSE 'OK' END AS nivel
FROM Item_Master i
LEFT JOIN Inventory_Stock s ON s.ItemID = i.ItemID
WHERE i.ReorderPoint > 0
GROUP BY i.ItemID
ORDER BY nivel, i.SKU;

-- Q2. Dónde se usa un artículo (CTE recursiva; contraparte SQL del DFS)
WITH RECURSIVE up(sku, parent_id, nivel, camino) AS (
    SELECT c.SKU, b.ParentItemID, 1, ARRAY[c.SKU]::text[]
    FROM Bill_Of_Materials b JOIN Item_Master c ON c.ItemID = b.ComponentItemID
    WHERE c.SKU = 'MB-B650'
    UNION ALL
    SELECT u.sku, b.ParentItemID, u.nivel + 1, u.camino || p.SKU::text
    FROM up u
    JOIN Item_Master p ON p.ItemID = u.parent_id
    JOIN Bill_Of_Materials b ON b.ComponentItemID = u.parent_id
)
SELECT p.SKU AS ensamble, p.LifecycleStatus, u.nivel, array_to_string(u.camino || p.SKU::text, ' < ') AS camino
FROM up u JOIN Item_Master p ON p.ItemID = u.parent_id
ORDER BY u.nivel, ensamble;

-- Q3. Explosión de materiales de una Gaming PC
WITH RECURSIVE down(item_id, qty, nivel) AS (
    SELECT b.ComponentItemID, b.Quantity::numeric, 1
    FROM Bill_Of_Materials b JOIN Item_Master p ON p.ItemID = b.ParentItemID
    WHERE p.SKU = 'PC-GAMING-01'
    UNION ALL
    SELECT b.ComponentItemID, (d.qty * b.Quantity)::numeric, d.nivel + 1
    FROM down d JOIN Bill_Of_Materials b ON b.ParentItemID = d.item_id
)
SELECT i.SKU, i.LifecycleStatus, SUM(d.qty) AS cantidad_por_pc, MAX(d.nivel) AS nivel
FROM down d JOIN Item_Master i ON i.ItemID = d.item_id
GROUP BY i.ItemID ORDER BY nivel, i.SKU;

-- Q4. Proveedores aprobados y lead time (insumo de Hill Climbing)
SELECT i.SKU, s.SupplierCode, x.LeadTimeDays, x.MinOrderQty, x.IsApproved, x.IsPreferred
FROM Item_Supplier x JOIN Supplier s USING (SupplierID) JOIN Item_Master i USING (ItemID)
ORDER BY i.SKU;

-- Q5. Consumo diario de los últimos 120 días (serie que reproduce el simulador)
SELECT i.SKU, COUNT(DISTINCT t.TransactionDate::date) AS dias_con_salida,
       SUM(t.Quantity) AS consumo_120d, ROUND(SUM(t.Quantity) / 120.0, 2) AS promedio_diario
FROM Inventory_Transaction t JOIN Item_Master i USING (ItemID)
WHERE t.Effect = 'SUBTRACT' AND t.TransactionDate >= now() - interval '120 days'
GROUP BY i.SKU ORDER BY consumo_120d DESC;

-- Q6. Historial de ajustes de umbrales del agente
SELECT i.SKU, h.LeadTimeDays, h.OldReorderPoint, h.NewReorderPoint, h.OldEarlyWarning, h.NewEarlyWarning,
       h.CostBefore, h.CostAfter, h.FillRateBefore, h.FillRateAfter, h.Iterations, h.CreatedAt
FROM Item_Policy_History h JOIN Item_Master i USING (ItemID)
ORDER BY h.CreatedAt, i.SKU;

-- Q7. Bitácora de ciclo de vida (EVT-402)
SELECT i.SKU, l.FromStatus, l.ToStatus, l.Reason, l.ChangedBy, l.ChangedAt
FROM Item_Lifecycle_Log l JOIN Item_Master i USING (ItemID)
ORDER BY l.ChangedAt;

-- Q8. Alertas abiertas del agente
SELECT a.AlertID, i.SKU, a.AlertType, a.Severity, a.Message, a.CreatedAt
FROM Guardian_Alert a LEFT JOIN Item_Master i USING (ItemID)
WHERE a.Status = 'ABIERTA'
ORDER BY CASE a.Severity WHEN 'ALTA' THEN 1 WHEN 'MEDIA' THEN 2 ELSE 3 END, i.SKU;

-- Q9. Movimientos ejecutados por el agente
SELECT m.MovementID, m.MovementType, i.SKU, t.Effect, t.Quantity, t.WarehouseAffected, m.CreatedAt
FROM Inventory_Movements m
JOIN Inventory_Transaction t USING (MovementID)
JOIN Item_Master i ON i.ItemID = t.ItemID
WHERE m.RequestedBy = 'guardian-185348'
ORDER BY m.MovementID;
