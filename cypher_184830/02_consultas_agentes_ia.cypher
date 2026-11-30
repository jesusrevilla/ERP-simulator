// 1. Trazabilidad completa: Empleado -> Orden -> Producto y monto subtotal
MATCH (e:Empleado)-[:GENERO_ORDEN]->(o:OrdenCompra)-[c:CONTIENE_PRODUCTO]->(p:Producto)
RETURN e.matricula AS Matricula,
       e.nombre AS Operador,
       o.folio AS Orden,
       o.estado AS Estado,
       p.sku AS SKU,
       p.nombre AS Producto,
       c.cantidad AS Cantidad,
       (c.cantidad * p.precio) AS Subtotal;

// 2. Detección de productos con alta demanda en órdenes activas (para agente de reabastecimiento)
MATCH (o:OrdenCompra)-[c:CONTIENE_PRODUCTO]->(p:Producto)
WITH p, SUM(c.cantidad) AS TotalSolicitado, COUNT(o) AS FrecuenciaOrdenes
WHERE TotalSolicitado >= p.stock_minimo
RETURN p.sku AS SKU,
       p.nombre AS Producto,
       TotalSolicitado,
       p.stock_minimo AS StockMinimo,
       'ALERTA_REABASTECIMIENTO' AS AccionSugeridaIA;

// 3. Órdenes pendientes de autorización o despacho por operador
MATCH (e:Empleado)-[:GENERO_ORDEN]->(o:OrdenCompra {estado: 'Pendiente'})-[c:CONTIENE_PRODUCTO]->(p:Producto)
RETURN o.folio AS OrdenPendiente,
       e.nombre AS Responsable,
       COLLECT(p.nombre + ' (x' + toString(c.cantidad) + ')') AS Articulos;