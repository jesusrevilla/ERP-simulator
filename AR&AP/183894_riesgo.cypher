// clientes con múltiples facturas vencidas conectadas en el grafo
MATCH (c:Cliente)-[:TIENE_FACTURA]->(f:Factura {estado: 'VENCIDA'})
WITH c, collect(f) AS facturas_vencidas
WHERE size(facturas_vencidas) >= 2
RETURN c.id_cliente AS id_cliente,
       c.razon_social AS cliente,
       c.limite_credito AS limite_credito,
       size(facturas_vencidas) AS facturas_vencidas,
       reduce(saldo_total = 0.0, fac IN facturas_vencidas | saldo_total + toFloat(fac.saldo)) AS saldo_vencido_total
ORDER BY saldo_vencido_total DESC;
