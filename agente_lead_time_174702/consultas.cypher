// Carga (ver CYPHER_CARGA en agente_lead_time.py). Modelo:
// (Proveedor)-[:SURTE]->(Componente)
// (Proveedor)-[:EMITIO_ENTREGA]->(Orden)-[:DE]->(Componente)
// (Orden)-[:RECIBIDA_EN]->(Recepcion)

// 1. Lead time real por proveedor y componente (media, desviacion, P95, retraso)
MATCH (p:Proveedor)-[:EMITIO_ENTREGA]->(o:Orden)-[:DE]->(c:Componente),
      (o)-[:RECIBIDA_EN]->(r:Recepcion)
WITH p.id AS proveedor, c.id AS componente,
     duration.inDays(o.emision, r.fecha).days AS lt_real,
     duration.inDays(o.emision, o.prometida).days AS lt_prometido
RETURN proveedor, componente, count(*) AS entregas,
       avg(lt_real) AS media, stDev(lt_real) AS desviacion,
       percentileCont(lt_real, 0.95) AS p95, avg(lt_real - lt_prometido) AS retraso_promedio
ORDER BY proveedor, componente;

// 2. Ordenes abiertas (sin recepcion) con proveedor
MATCH (p:Proveedor)-[:EMITIO_ENTREGA]->(o:Orden)-[:DE]->(c:Componente)
WHERE NOT (o)-[:RECIBIDA_EN]->(:Recepcion)
RETURN o.id AS orden, p.id AS proveedor, c.id AS componente, o.emision, o.prometida;

// 3. Proveedores con entregas tardias frecuentes
MATCH (p:Proveedor)-[:EMITIO_ENTREGA]->(o:Orden)-[:RECIBIDA_EN]->(r:Recepcion)
WITH p.id AS proveedor, count(*) AS total,
     sum(CASE WHEN r.fecha > o.prometida THEN 1 ELSE 0 END) AS tardias
RETURN proveedor, total, tardias, round(100.0 * tardias / total) AS porcentaje_tarde
ORDER BY porcentaje_tarde DESC;
