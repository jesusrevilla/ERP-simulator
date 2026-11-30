// 09. Consultas para revisar el resultado en Neo4j Browser (capturas de evidencia)

// a) Grafo completo de rutas, centros y órdenes
MATCH (h:HojaRuta)-[r1:TIENE_OPERACION]->(op:Operacion)-[r2:SE_REALIZA_EN|ALTERNATIVA]->(ct:CentroTrabajo)
OPTIONAL MATCH (od:OrdenProduccion)-[r3:USA_RUTA]->(h)
RETURN h, r1, op, r2, ct, od, r3;

// b) Decisiones del agente y lo que afectan
MATCH (d:Decision)-[r]->(n)
RETURN d, r, n;

// c) Tabla de decisiones
MATCH (d:Decision)-[:SOBRE]->(ct:CentroTrabajo)
OPTIONAL MATCH (d)-[:AFECTA]->(od:OrdenProduccion)
OPTIONAL MATCH (d)-[:MUEVE_A]->(dest:CentroTrabajo)
RETURN d.id AS id, d.regla AS regla, d.tipo AS tipo, d.severidad AS severidad,
       d.estado AS estado, ct.codigo AS centro, od.folio AS orden,
       dest.codigo AS destino, d.detalle AS detalle
ORDER BY id;
