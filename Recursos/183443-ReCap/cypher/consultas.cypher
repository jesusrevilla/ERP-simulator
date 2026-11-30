// ReCap: consultas Cypher (3.3).
// En Neo4j Browser define antes los parámetros, por ejemplo:
//   :param codigo => 'ENS-01'
//   :param orden => 'OC-1001'

// 1. Donde se usa un recurso (evento Resource.WhereUsedQueried)
MATCH (r:Recurso {codigo: $codigo})<-[:REQUIERE]-(op:Operacion)<-[:INCLUYE]-(ruta:Ruta)
OPTIONAL MATCH (o:Orden)-[:SIGUE]->(ruta)
RETURN ruta.codigo AS ruta, op.codigo AS operacion, o.codigo AS orden
ORDER BY ruta, operacion, orden;

// 2. Sustitutos de un recurso (R14)
MATCH (s:Recurso)-[:SUSTITUYE_A]->(r:Recurso {codigo: $codigo})
RETURN s.codigo AS codigo, s.estado AS estado;

// 3. Recursos que necesita una orden
MATCH (o:Orden {codigo: $orden})-[:SIGUE]->(:Ruta)-[:INCLUYE]->(:Operacion)-[:REQUIERE]->(r:Recurso)
RETURN DISTINCT r.codigo AS recurso, r.estado AS estado;

// 4. ordenes en riesgo por recursos inactivos o en mantenimiento (R17)
MATCH (r:Recurso) WHERE r.estado IN ['inactivo', 'mantenimiento']
MATCH (r)<-[:REQUIERE]-(:Operacion)<-[:INCLUYE]-(:Ruta)<-[:SIGUE]-(o:Orden)
RETURN r.codigo AS recurso, r.estado AS estado, collect(DISTINCT o.codigo) AS ordenes;

// 5. Recursos con mantenimiento programado
MATCH (r:Recurso)-[:TIENE_MANTENIMIENTO]->(m:Mantenimiento)
RETURN r.codigo AS recurso, m.desde AS desde, m.hasta AS hasta
ORDER BY desde;
