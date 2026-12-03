// @constraint_socio
CREATE CONSTRAINT bpcom179798_socio IF NOT EXISTS FOR (s:BPC179798Socio) REQUIRE (s.run,s.card_code) IS UNIQUE
// @constraint_preferencia
CREATE CONSTRAINT bpcom179798_pref IF NOT EXISTS FOR (p:BPC179798Preferencia) REQUIRE (p.run,p.card_code,p.asunto) IS UNIQUE
// @constraint_canal
CREATE CONSTRAINT bpcom179798_canal IF NOT EXISTS FOR (c:BPC179798Canal) REQUIRE (c.run,c.nombre) IS UNIQUE
// @socios
UNWIND $rows AS row
MERGE (:BPC179798Socio {run:$run,card_code:row.card_code})
// @preferencias
UNWIND $rows AS row
MATCH (s:BPC179798Socio {run:$run,card_code:row.card_code})
MERGE (p:BPC179798Preferencia {run:$run,card_code:row.card_code,asunto:row.asunto})
SET p.idioma=row.idioma
MERGE (s)-[:BPC179798_CONFIGURA]->(p)
// @canales
UNWIND $rows AS row
MATCH (p:BPC179798Preferencia {run:$run,card_code:row.card_code,asunto:row.asunto})
MERGE (c:BPC179798Canal {run:$run,nombre:row.canal})
MERGE (p)-[r:BPC179798_USA]->(c)
SET r.prioridad=row.prioridad
// @resolver
MATCH (s:BPC179798Socio {run:$run,card_code:$card_code})-[:BPC179798_CONFIGURA]->(p:BPC179798Preferencia {run:$run,asunto:$asunto})-[r:BPC179798_USA]->(c:BPC179798Canal {run:$run})
WHERE c.nombre IN $disponibles
RETURN p.idioma AS idioma,c.nombre AS canal,r.prioridad AS prioridad
ORDER BY prioridad LIMIT 1
// @resumen
MATCH (s:BPC179798Socio {run:$run})
OPTIONAL MATCH (s)-[:BPC179798_CONFIGURA]->(p:BPC179798Preferencia)
OPTIONAL MATCH (p)-[r:BPC179798_USA]->(c:BPC179798Canal)
RETURN count(DISTINCT s) AS socios,count(DISTINCT p) AS preferencias,count(DISTINCT c) AS canales,count(DISTINCT r) AS rutas
