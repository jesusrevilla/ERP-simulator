// @constraint_run
CREATE CONSTRAINT rp179798_run IF NOT EXISTS FOR (r:RP179798Run) REQUIRE r.id IS UNIQUE
// @constraint_backup
CREATE CONSTRAINT rp179798_backup IF NOT EXISTS FOR (b:RP179798Backup) REQUIRE (b.run,b.id) IS UNIQUE
// @constraint_table
CREATE CONSTRAINT rp179798_table IF NOT EXISTS FOR (t:RP179798Table) REQUIRE (t.run,t.backup,t.name) IS UNIQUE
// @run
CREATE (:RP179798Run {id:$run, decision:$decision, rpo_minutes:$rpo})
// @backup
MATCH (r:RP179798Run {id:$run})
CREATE (b:RP179798Backup {run:$run,id:$id,age_seconds:$age,eligible:$eligible,findings:$findings,restorable:$restorable})
CREATE (r)-[:RP179798_EVALUA]->(b)
// @tables
MATCH (b:RP179798Backup {run:$run,id:$id})
UNWIND $tables AS row
CREATE (t:RP179798Table {run:$run,backup:$id,name:row.name,rows:row.rows})
CREATE (b)-[:RP179798_CONTIENE]->(t)
// @dependencies
UNWIND $deps AS dep
MATCH (a:RP179798Table {run:$run,backup:$id,name:dep[0]}),(b:RP179798Table {run:$run,backup:$id,name:dep[1]})
MERGE (a)-[:RP179798_DEPENDE_DE]->(b)
// @plan
MATCH (r:RP179798Run {id:$run})
UNWIND $plan AS item
CREATE (a:RP179798Action {run:$run,position:item.order,description:item.action})
CREATE (r)-[:RP179798_PLANIFICA]->(a)
// @select
MATCH (:RP179798Run {id:$run})-[:RP179798_EVALUA]->(b:RP179798Backup)
WHERE b.eligible = true
RETURN b.id AS id ORDER BY b.age_seconds,b.id LIMIT 1
// @recommend
MATCH (r:RP179798Run {id:$run}),(b:RP179798Backup {run:$run,id:$id})
MERGE (r)-[:RP179798_RECOMIENDA]->(b)
// @summary
MATCH (r:RP179798Run {id:$run})-[:RP179798_EVALUA]->(b:RP179798Backup)
OPTIONAL MATCH (b)-[:RP179798_CONTIENE]->(t:RP179798Table)
OPTIONAL MATCH (t)-[d:RP179798_DEPENDE_DE]->(:RP179798Table)
RETURN count(DISTINCT b) AS backups,count(DISTINCT t) AS tables,count(DISTINCT d) AS dependencies
