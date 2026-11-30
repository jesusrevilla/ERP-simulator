// =====================================================
// Agente de Planeacion de Demanda para el MRP - 182698
// Knowledge Graph: Producto - Componente - Proveedor - Pronostico
// =====================================================

// 1. Producto
MERGE (:Producto {nombre: 'Gaming PC'});

// 2. Componentes, proveedores y relaciones con el producto
UNWIND [
  {nombre: 'CPU Ryzen 7',       stock: 40,  en_transito: 10, lead_time: 10, proveedor: 'Proveedor Procesadores'},
  {nombre: 'Motherboard B650',  stock: 90,  en_transito: 20, lead_time: 12, proveedor: 'Proveedor Tarjetas Madre'},
  {nombre: 'RAM 16GB DDR5',     stock: 300, en_transito: 0,  lead_time: 7,  proveedor: 'Proveedor Memorias'},
  {nombre: 'SSD 1TB NVMe',      stock: 100, en_transito: 0,  lead_time: 7,  proveedor: 'Proveedor Almacenamiento'},
  {nombre: 'Power Supply 750W', stock: 60,  en_transito: 0,  lead_time: 14, proveedor: 'Proveedor Fuentes'},
  {nombre: 'Graphics Card RTX', stock: 20,  en_transito: 0,  lead_time: 45, proveedor: 'Proveedor Graficos'}
] AS c
MERGE (comp:Componente {nombre: c.nombre})
SET comp.stock = c.stock,
    comp.en_transito = c.en_transito,
    comp.lead_time = c.lead_time
MERGE (prov:Proveedor {nombre: c.proveedor})
MERGE (comp)-[:SUMINISTRADO_POR]->(prov)
WITH comp
MATCH (p:Producto {nombre: 'Gaming PC'})
MERGE (p)-[:REQUIERE {cantidad: 1}]->(comp);

// 3. Pronostico de demanda (equivale a una fila de demand_forecasts)
MERGE (f:Pronostico {periodo: '2026-12'})
SET f.cantidad = 100,
    f.dias_hasta_necesidad = 30
WITH f
MATCH (p:Producto {nombre: 'Gaming PC'})
MERGE (f)-[:PRONOSTICA_DEMANDA_DE]->(p);

// =====================================================
// CONSULTAS DEL AGENTE
// =====================================================

// Q1. Necesidad vs inventario por componente
MATCH (f:Pronostico)-[:PRONOSTICA_DEMANDA_DE]->(p:Producto)-[r:REQUIERE]->(c:Componente)
WITH c, sum(f.cantidad * r.cantidad) AS necesidad, min(f.dias_hasta_necesidad) AS dias
RETURN c.nombre AS componente,
       necesidad,
       c.stock + c.en_transito AS disponible,
       necesidad - (c.stock + c.en_transito) AS faltante,
       c.lead_time AS lead_time,
       dias AS dias_hasta_necesidad
ORDER BY faltante DESC;

// Q2. Componentes en riesgo: hay faltante y el lead time no alcanza
MATCH (f:Pronostico)-[:PRONOSTICA_DEMANDA_DE]->(p:Producto)-[r:REQUIERE]->(c:Componente)
WITH c, sum(f.cantidad * r.cantidad) AS necesidad, min(f.dias_hasta_necesidad) AS dias
WHERE necesidad > c.stock + c.en_transito AND c.lead_time > dias
RETURN c.nombre AS componente_en_riesgo,
       necesidad - (c.stock + c.en_transito) AS faltante,
       c.lead_time AS lead_time,
       dias AS dias_disponibles;

// Q3. A que proveedor hay que pedirle y cuanto
MATCH (f:Pronostico)-[:PRONOSTICA_DEMANDA_DE]->(p:Producto)-[r:REQUIERE]->(c:Componente)-[:SUMINISTRADO_POR]->(prov:Proveedor)
WITH prov, c, sum(f.cantidad * r.cantidad) AS necesidad
WHERE necesidad > c.stock + c.en_transito
RETURN prov.nombre AS proveedor,
       collect(c.nombre) AS componentes,
       sum(necesidad - c.stock - c.en_transito) AS unidades_a_pedir
ORDER BY unidades_a_pedir DESC;
