// Consultas Cypher del Knowledge Graph de Control Transaccional (184661)
// Grafo: (Documento {id, estado})-[:INCLUYE {cantidad}]->(Producto {sku, stock})

// K01. Estado de cada documento y sus renglones
MATCH (d:Documento)
OPTIONAL MATCH (d)-[i:INCLUYE]->(:Producto)
RETURN d.id AS documento, d.estado AS estado, count(i) AS renglones, sum(i.cantidad) AS unidades
ORDER BY documento;

// K02. Existencias actuales por producto
MATCH (p:Producto)
RETURN p.sku AS producto, p.stock AS stock
ORDER BY producto;

// K03. Ventas en Borrador que no se pueden surtir (alerta para el agente)
MATCH (d:Documento {estado: 'Borrador'})-[i:INCLUYE]->(p:Producto)
WHERE d.id STARTS WITH 'V' AND p.stock < i.cantidad
RETURN d.id AS venta, p.sku AS producto, i.cantidad AS solicitado, p.stock AS disponible,
       i.cantidad - p.stock AS faltante;

// K04. Unidades vendidas por producto en ventas confirmadas
MATCH (d:Documento {estado: 'Confirmada'})-[i:INCLUYE]->(p:Producto)
WHERE d.id STARTS WITH 'V'
RETURN p.sku AS producto, sum(i.cantidad) AS unidades_vendidas
ORDER BY unidades_vendidas DESC;

// K05. Productos compartidos entre documentos (impacto si falla uno)
MATCH (d1:Documento)-[:INCLUYE]->(p:Producto)<-[:INCLUYE]-(d2:Documento)
WHERE d1.id < d2.id
RETURN p.sku AS producto, d1.id AS documento_1, d2.id AS documento_2
ORDER BY producto, documento_1, documento_2;
