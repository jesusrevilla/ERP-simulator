// ReCap: grafo en Neo4j (3.3). Cada sentencia termina en punto y coma.
// Los nodos Recurso, Calendario y Mantenimiento los sincroniza Python desde PostgreSQL;
// aquí se cargan las restricciones y las rutas, operaciones, órdenes y sustitutos.
//Cristian David Villanueva Venegas 183443

CREATE CONSTRAINT recurso_codigo IF NOT EXISTS FOR (r:Recurso) REQUIRE r.codigo IS UNIQUE;
CREATE CONSTRAINT calendario_nombre IF NOT EXISTS FOR (c:Calendario) REQUIRE c.nombre IS UNIQUE;
CREATE CONSTRAINT operacion_codigo IF NOT EXISTS FOR (o:Operacion) REQUIRE o.codigo IS UNIQUE;
CREATE CONSTRAINT ruta_codigo IF NOT EXISTS FOR (r:Ruta) REQUIRE r.codigo IS UNIQUE;
CREATE CONSTRAINT orden_codigo IF NOT EXISTS FOR (o:Orden) REQUIRE o.codigo IS UNIQUE;

MERGE (ruta:Ruta {codigo: 'RUT-ENS'})
MERGE (ope1:Operacion {codigo: 'OPE-ENSAMBLE'})
MERGE (ope2:Operacion {codigo: 'OPE-MONTAJE'})
MERGE (r1:Recurso {codigo: 'ENS-01'})
MERGE (r2:Recurso {codigo: 'OP-01'})
MERGE (ruta)-[:INCLUYE]->(ope1)
MERGE (ruta)-[:INCLUYE]->(ope2)
MERGE (ope1)-[:REQUIERE]->(r1)
MERGE (ope2)-[:REQUIERE]->(r2);

MERGE (ruta:Ruta {codigo: 'RUT-SOLDADURA'})
MERGE (ope3:Operacion {codigo: 'OPE-SOLDAR'})
MERGE (ope4:Operacion {codigo: 'OPE-INSPECCION'})
MERGE (r3:Recurso {codigo: 'SOL-01'})
MERGE (r4:Recurso {codigo: 'INS-01'})
MERGE (ruta)-[:INCLUYE]->(ope3)
MERGE (ruta)-[:INCLUYE]->(ope4)
MERGE (ope3)-[:REQUIERE]->(r3)
MERGE (ope4)-[:REQUIERE]->(r4);

// Órdenes de producción y la ruta que siguen
MERGE (e1:Ruta {codigo: 'RUT-ENS'})
MERGE (e2:Ruta {codigo: 'RUT-SOLDADURA'})
MERGE (o1:Orden {codigo: 'OC-1001'})
MERGE (o2:Orden {codigo: 'OC-1002'})
MERGE (o3:Orden {codigo: 'OC-1003'})
MERGE (o1)-[:SIGUE]->(e1)
MERGE (o2)-[:SIGUE]->(e1)
MERGE (o3)-[:SIGUE]->(e2);

// Sustitutos (R14): las dos ensambladoras se pueden sustituir entre sí
MERGE (a:Recurso {codigo: 'ENS-01'})
MERGE (b:Recurso {codigo: 'ENS-02'})
MERGE (a)-[:SUSTITUYE_A]->(b)
MERGE (b)-[:SUSTITUYE_A]->(a);
