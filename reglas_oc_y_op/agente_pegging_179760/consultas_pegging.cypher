// Consultas de solo lectura compatibles 100% con esquema_neo4j.cypher

// 1. Estado actual de inventario del material
MATCH (m:Material {id: "MP-50"})
RETURN m.id AS id,
       m.stock_fisico AS stock_fisico,
       m.stock_reservado AS stock_reservado,
       (m.stock_fisico - m.stock_reservado) AS stock_libre,
       m.punto_reorden AS punto_reorden;

// 2. OPs activas que consumen el material (Order Pegging de demanda)
MATCH (op:OrdenProduccion)-[c:CONSUME]->(m:Material {id: "MP-50"})
WHERE op.estado IN ["Planeada", "En Proceso"]
RETURN op.id AS idOP,
       op.estado AS estado,
       op.cantidad_a_fabricar AS cantidad_a_fabricar,
       c.cantidad_requerida AS cantidad_requerida,
       m.stock_reservado AS stock_reservado_material;

// 3. OCs en tránsito que abastecen el material (Order Pegging de suministro)
MATCH (oc:OrdenCompra)-[i:PIDE]->(m:Material {id: "MP-50"})
WHERE oc.estado IN ["Pendiente", "Parcialmente Recibida"]
RETURN oc.id AS idOC,
       oc.estado AS estado,
       (i.cantidad - i.cantidad_recibida) AS cantidad_pendiente,
       toString(date(oc.fecha_creacion) + duration({days: 30})) AS fecha_estimada_llegada;
