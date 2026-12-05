-- =====================================================================
-- Datos semilla del Agente ItemMaster Guardian - 185348
-- Línea Gaming PC de TechAssembly S.A.: producto terminado, subensamble
-- "Motherboard pre-ensamblada" (ACT-PREP-MB-01 de 179804) y sus 6
-- componentes, más artículos obsoletos, suspendidos y en desarrollo.
-- 120 días de consumo diario para calibrar puntos de reorden.
-- =====================================================================

INSERT INTO Warehouse_Catalog VALUES
 ('ALM-PROD',  'Almacén de Producción',     TRUE),
 ('ALM-MP',    'Almacén de Materia Prima',  TRUE),
 ('ALM-CEDIS', 'CEDIS San Luis Potosí',     TRUE),
 ('ALM-OLD',   'Almacén temporal (cerrado)', FALSE);

INSERT INTO Supplier (SupplierCode, Name) VALUES
 ('SUP-AMD', 'AMD México'), ('SUP-ASUS', 'ASUS Distribución'), ('SUP-KINGSTON', 'Kingston Technology'),
 ('SUP-SAMSUNG', 'Samsung Semiconductor'), ('SUP-CORSAIR', 'Corsair Components'),
 ('SUP-NVIDIA', 'NVIDIA Partner Network'), ('SUP-GEN', 'Proveedor Genérico SLP');

-- SKU, nombre, estado, UoM, tipo de abastecimiento, costo, SS, ROP, EWT, bloqueo de calidad
INSERT INTO Item_Master (SKU, ItemName, Description, LifecycleStatus, BaseUoM, ProcurementType, StandardCost,
                         SafetyStock, ReorderPoint, EarlyWarningThreshold, QualityHold) VALUES
 ('PC-GAMING-01',  'Gaming PC',                     'Gaming PC Ryzen 7 / RTX 4070',      'Activo',        'PZA', 'FABRICACION', 28500, 2,   0,   0,   FALSE),
 ('SUB-MB-PREP',   'Motherboard pre-ensamblada',    'MB B650 + CPU + RAM + SSD',         'Activo',        'PZA', 'FABRICACION', 12600, 2,   0,   0,   FALSE),
 ('CPU-RYZEN-7',   'CPU Ryzen 7',                   'Procesador AMD Ryzen 7 7700X',      'Activo',        'PZA', 'COMPRA',      6200,  10,  15,  25,  FALSE),
 ('MB-B650',       'Motherboard B650',              'Tarjeta madre B650 AM5',            'Activo',        'PZA', 'COMPRA',      3900,  10,  15,  25,  FALSE),
 ('RAM-16GB-DDR5', 'RAM 16GB DDR5',                 'Memoria 16GB DDR5 5600',            'Activo',        'PZA', 'COMPRA',      1100,  20,  30,  45,  FALSE),
 ('SSD-1TB-NVME',  'SSD 1TB NVMe',                  'SSD 1TB NVMe M.2',                  'Activo',        'PZA', 'COMPRA',      1300,  10,  15,  25,  FALSE),
 ('PSU-750W',      'Power Supply 750W',             'Fuente de poder 750W 80+ Gold',     'Activo',        'PZA', 'COMPRA',      1700,  10,  12,  20,  FALSE),
 ('GPU-RTX',       'Graphics Card RTX',             'Tarjeta de video RTX 4070 12GB',    'Activo',        'PZA', 'COMPRA',      11500, 5,   8,   12,  FALSE),
 ('CASE-ATX',      'Gabinete ATX',                  'Gabinete ATX con ventilación',      'Activo',        'PZA', 'COMPRA',      900,   5,   8,   12,  FALSE),
 ('PASTA-TERM',    'Pasta térmica',                 'Pasta térmica (gramos)',            'Activo',        'G',   'COMPRA',      1.5,   100, 150, 250, FALSE),
 ('RAM-32GB-DDR5', 'RAM 32GB DDR5',                 'Memoria 32GB DDR5 6000',            'Activo',        'PZA', 'COMPRA',      2100,  5,   8,   12,  FALSE),
 ('GPU-RTX-3060',  'Graphics Card RTX 3060',        'Tarjeta de video RTX 3060',         'Obsoleto',      'PZA', 'COMPRA',      7000,  0,   0,   0,   FALSE),
 ('PSU-650W',      'Power Supply 650W',             'Fuente de poder 650W (lote con falla)', 'Suspendido', 'PZA', 'COMPRA',      1300,  5,   8,   12,  TRUE),
 ('SSD-2TB-NVME',  'SSD 2TB NVMe',                  'SSD 2TB NVMe Gen4 (en evaluación)', 'En Desarrollo', 'PZA', 'COMPRA',      2400,  0,   0,   0,   FALSE),
 ('PC-GAMING-LITE','Gaming PC Lite',                'Modelo anterior con RTX 3060',      'Obsoleto',      'PZA', 'FABRICACION', 19000, 0,   0,   0,   FALSE),
 ('PC-GAMING-PRO', 'Gaming PC Pro',                 'Modelo nuevo en desarrollo',        'En Desarrollo', 'PZA', 'FABRICACION', 33000, 0,   0,   0,   FALSE);

INSERT INTO Bill_Of_Materials (ParentItemID, ComponentItemID, Quantity)
SELECT p.ItemID, c.ItemID, b.q
FROM (VALUES
  ('PC-GAMING-01',   'SUB-MB-PREP',   1), ('PC-GAMING-01',  'PSU-750W',      1),
  ('PC-GAMING-01',   'GPU-RTX',       1), ('PC-GAMING-01',  'CASE-ATX',      1),
  ('SUB-MB-PREP',    'MB-B650',       1), ('SUB-MB-PREP',   'CPU-RYZEN-7',   1),
  ('SUB-MB-PREP',    'RAM-16GB-DDR5', 2), ('SUB-MB-PREP',   'SSD-1TB-NVME',  1),
  ('SUB-MB-PREP',    'PASTA-TERM',    4),
  ('PC-GAMING-LITE', 'GPU-RTX-3060',  1), ('PC-GAMING-LITE','PSU-650W',      1),
  ('PC-GAMING-LITE', 'MB-B650',       1),
  ('PC-GAMING-PRO',  'SUB-MB-PREP',   1), ('PC-GAMING-PRO', 'PSU-650W',      1),
  ('PC-GAMING-PRO',  'GPU-RTX',       1), ('PC-GAMING-PRO', 'CASE-ATX',      1)
) AS b(parent, comp, q)
JOIN Item_Master p ON p.SKU = b.parent
JOIN Item_Master c ON c.SKU = b.comp;

INSERT INTO Item_Supplier (ItemID, SupplierID, LeadTimeDays, MinOrderQty, IsApproved, IsPreferred)
SELECT i.ItemID, s.SupplierID, x.lt, x.moq, x.ok, TRUE
FROM (VALUES
  ('CPU-RYZEN-7',   'SUP-AMD',      14, 10,  TRUE),
  ('MB-B650',       'SUP-ASUS',     10, 10,  TRUE),
  ('RAM-16GB-DDR5', 'SUP-KINGSTON', 7,  20,  TRUE),
  ('RAM-32GB-DDR5', 'SUP-KINGSTON', 7,  5,   TRUE),
  ('SSD-1TB-NVME',  'SUP-SAMSUNG',  12, 10,  TRUE),
  ('SSD-2TB-NVME',  'SUP-SAMSUNG',  12, 5,   FALSE),
  ('PSU-750W',      'SUP-CORSAIR',  5,  5,   TRUE),
  ('PSU-650W',      'SUP-CORSAIR',  5,  5,   TRUE),
  ('GPU-RTX',       'SUP-NVIDIA',   21, 5,   TRUE),
  ('CASE-ATX',      'SUP-GEN',      3,  10,  TRUE),
  ('PASTA-TERM',    'SUP-GEN',      3,  500, TRUE)
) AS x(sku, sup, lt, moq, ok)
JOIN Item_Master i ON i.SKU = x.sku
JOIN Supplier s ON s.SupplierCode = x.sup;

-- ---------------------------------------------------------------------
-- Movimientos: entrada inicial (hace 121 días) y 120 días de consumo
-- de producción. Producción diaria = (día*7) mod 4 PCs + 3 extra cada 30 días.
-- ---------------------------------------------------------------------
CREATE FUNCTION pg_temp.mov(p_sku TEXT, p_wh TEXT, p_effect TEXT, p_qty INT, p_days INT) RETURNS VOID
LANGUAGE plpgsql AS $$
DECLARE v_mov INT;
BEGIN
    IF p_qty <= 0 THEN RETURN; END IF;
    INSERT INTO Inventory_Movements (MovementType, RequestedBy, CreatedAt)
    VALUES (CASE WHEN p_effect = 'ADD' THEN 'ENTRADA' ELSE 'SALIDA' END, 'seed_185348',
            now() - make_interval(days => p_days))
    RETURNING MovementID INTO v_mov;
    INSERT INTO Inventory_Transaction (MovementID, ItemID, TransactionDate, Effect, Quantity, WarehouseAffected)
    SELECT v_mov, ItemID, now() - make_interval(days => p_days), p_effect, p_qty, p_wh
    FROM Item_Master WHERE SKU = p_sku;
END $$;

SELECT pg_temp.mov(s, w, 'ADD', q, 121) FROM (VALUES
 ('CPU-RYZEN-7','ALM-PROD',250), ('CPU-RYZEN-7','ALM-MP',30), ('MB-B650','ALM-PROD',220),
 ('RAM-16GB-DDR5','ALM-PROD',420), ('SSD-1TB-NVME','ALM-PROD',205), ('PSU-750W','ALM-PROD',230),
 ('GPU-RTX','ALM-PROD',200), ('CASE-ATX','ALM-PROD',260), ('PASTA-TERM','ALM-PROD',1000),
 ('RAM-32GB-DDR5','ALM-MP',15), ('GPU-RTX-3060','ALM-CEDIS',4), ('PSU-650W','ALM-MP',6),
 ('SUB-MB-PREP','ALM-PROD',3), ('PC-GAMING-01','ALM-PROD',6)) AS t(s, w, q);

SELECT pg_temp.mov(c.sku, 'ALM-PROD', 'SUBTRACT', (c.factor * pcs.n)::INT, pcs.d)
FROM (SELECT d, ((d * 7) % 4) + CASE WHEN d % 30 = 0 THEN 3 ELSE 0 END AS n
      FROM generate_series(1, 120) AS d) pcs
CROSS JOIN (VALUES ('CPU-RYZEN-7', 1), ('MB-B650', 1), ('RAM-16GB-DDR5', 2), ('SSD-1TB-NVME', 1),
                   ('PSU-750W', 1), ('GPU-RTX', 1), ('CASE-ATX', 1), ('PASTA-TERM', 4)) AS c(sku, factor)
ORDER BY pcs.d DESC;
