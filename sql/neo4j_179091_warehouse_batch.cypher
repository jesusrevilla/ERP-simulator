// ============================================================================
// Knowledge Graph: Almacenes (Warehouse) y Lotes (Item_Batch) - Matrícula 179091
// ============================================================================

// 1. Restricciones de unicidad
CREATE CONSTRAINT warehouse_id_unique IF NOT EXISTS
FOR (w:Warehouse) REQUIRE w.warehouse_id IS UNIQUE;

CREATE CONSTRAINT batch_code_unique IF NOT EXISTS
FOR (b:ItemBatch) REQUIRE b.batch_code IS UNIQUE;

CREATE CONSTRAINT item_id_unique IF NOT EXISTS
FOR (i:Item) REQUIRE i.item_id IS UNIQUE;

// 2. Carga de nodos de ejemplo (Almacenes, Artículos y Lotes)
MERGE (w1:Warehouse {warehouse_id: 'WH-01', name: 'Almacén Central SLP', location: 'Zona Industrial', capacity: 5000})
MERGE (w2:Warehouse {warehouse_id: 'WH-02', name: 'Almacén Secundario', location: 'Parque Millenium', capacity: 2500})

MERGE (i1:Item {item_id: 'ITM-100', name: 'Procesador Ryzen 7', category: 'Componentes'})
MERGE (i2:Item {item_id: 'ITM-200', name: 'Pasta Térmica Industrial', category: 'Consumibles'})

MERGE (b1:ItemBatch {
  batch_code: 'BATCH-2026-001',
  quantity: 120,
  manufacturing_date: date('2026-01-15'),
  expiration_date: date('2026-12-20'),
  status: 'ACTIVE'
})
MERGE (b2:ItemBatch {
  batch_code: 'BATCH-2026-002',
  quantity: 45,
  manufacturing_date: date('2026-06-01'),
  expiration_date: date('2027-06-01'),
  status: 'ACTIVE'
})
MERGE (b3:ItemBatch {
  batch_code: 'BATCH-2026-003',
  quantity: 15,
  manufacturing_date: date('2025-11-10'),
  expiration_date: date('2026-12-10'),
  status: 'NEAR_EXPIRY'
})

// 3. Relaciones (Lote -> Artículo y Lote -> Almacén)
MERGE (b1)-[:BELONGS_TO]->(i1)
MERGE (b1)-[:STORED_IN]->(w1)

MERGE (b2)-[:BELONGS_TO]->(i1)
MERGE (b2)-[:STORED_IN]->(w2)

MERGE (b3)-[:BELONGS_TO]->(i2)
MERGE (b3)-[:STORED_IN]->(w1);

// ============================================================================
// 4. Consultas Analíticas para Agentes Inteligentes
// ============================================================================

// Consulta A: Detectar lotes próximos a caducar (en los siguientes 30 días)
MATCH (b:ItemBatch)-[:BELONGS_TO]->(i:Item), (b)-[:STORED_IN]->(w:Warehouse)
WHERE b.expiration_date <= date() + duration({days: 30})
RETURN b.batch_code AS lote, i.name AS articulo, w.name AS almacen,
       b.quantity AS cantidad, b.expiration_date AS caducidad
ORDER BY b.expiration_date ASC;

// Consulta B: Inventario total agrupado por almacén y artículo
MATCH (b:ItemBatch)-[:BELONGS_TO]->(i:Item), (b)-[:STORED_IN]->(w:Warehouse)
RETURN w.name AS almacen, i.name AS articulo, sum(b.quantity) AS stock_total
ORDER BY almacen, stock_total DESC;

// Consulta C: Trazabilidad completa de un artículo a través de sus lotes y ubicaciones
MATCH (i:Item {item_id: 'ITM-100'})<-[:BELONGS_TO]-(b:ItemBatch)-[:STORED_IN]->(w:Warehouse)
RETURN i.name AS articulo, b.batch_code AS lote, b.status AS estado, w.location AS ubicacion;
