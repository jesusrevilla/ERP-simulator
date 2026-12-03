MERGE (r:Ruta175877 {codigo: $ruta})
WITH r
UNWIND $etapas AS e
MERGE (r)-[:TIENE]->(n:Etapa175877 {ruta: $ruta, secuencia: e.secuencia})
SET n.nombre = e.nombre, n.procesadas = e.procesadas,
    n.retrabajadas = e.retrabajadas, n.desechadas = e.desechadas
MERGE (m:Material175877 {nombre: e.material})
SET m.inventario = e.inventario
MERGE (n)-[:USA]->(m);

MATCH (:Ruta175877 {codigo: $ruta})-[:TIENE]->(n:Etapa175877)-[:USA]->(m:Material175877)
RETURN n.secuencia AS secuencia, n.nombre AS nombre, m.nombre AS material,
       m.inventario AS inventario, n.procesadas AS procesadas,
       n.retrabajadas AS retrabajadas, n.desechadas AS desechadas
ORDER BY secuencia;
