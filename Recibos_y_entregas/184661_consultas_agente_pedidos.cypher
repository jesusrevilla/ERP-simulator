// Consultas Cypher del Knowledge Graph del Agente de Pedidos, Stock y Picking (184661)
// Grafo: (Pedido {id, cantidad, estado})-[:SURTE_DE]->(Lote {id, caducidad})
//        (Pedido)-[:RESERVA {cantidad}]->(Articulo {id, stock, reservado})

// K01. Estado de cada pedido
MATCH (p:Pedido)
RETURN p.id AS pedido, p.cantidad AS cantidad, p.estado AS estado
ORDER BY pedido;

// K02. Stock reservado y disponible por artículo (RN-01 / DI-01)
MATCH (p:Pedido)-[r:RESERVA]->(a:Articulo)
RETURN a.id AS articulo, a.stock AS stock, a.reservado AS reservado,
       a.stock - a.reservado AS disponible, collect(p.id) AS pedidos
ORDER BY articulo;

// K03. Lote con el que se surte cada pedido y días para caducar (RN-02)
MATCH (p:Pedido)-[:SURTE_DE]->(l:Lote)
RETURN p.id AS pedido, l.id AS lote, toString(l.caducidad) AS caducidad,
       duration.inDays(date(), l.caducidad).days AS dias_para_caducar
ORDER BY pedido;

// K04. Lotes que caducan en los próximos 90 días (alerta preventiva)
MATCH (l:Lote)
WHERE l.caducidad <= date() + duration({days: 90})
RETURN l.id AS lote, toString(l.caducidad) AS caducidad
ORDER BY caducidad;

// K05. Pedidos validados que no tienen reserva (incidencia para escalar)
MATCH (p:Pedido)
WHERE p.estado = 'VALIDADO' AND NOT EXISTS { MATCH (p)-[:RESERVA]->(:Articulo) }
RETURN p.id AS pedido, p.cantidad AS cantidad;

// K06. Trazabilidad completa: lote -> pedido -> artículo
MATCH (l:Lote)<-[:SURTE_DE]-(p:Pedido)-[r:RESERVA]->(a:Articulo)
RETURN l.id AS lote, p.id AS pedido, r.cantidad AS cantidad_reservada, a.id AS articulo;
