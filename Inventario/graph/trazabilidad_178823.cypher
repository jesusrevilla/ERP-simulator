// =====================================================================
// GRAFO DE TRAZABILIDAD DE INVENTARIO - 178823
// Fuente: esquema PostgreSQL `erp` (cargado con load_trazabilidad_178823.py)
//
// Nodos:
//   (:Item {item_code, description, batch_managed, serial_managed})
//   (:Batch {batch_id, item_code, batch_number, expiry_date})
//   (:Serial {serial_id, item_code, serial, status})
//   (:Warehouse {warehouse_id, code, name, type})
//   (:Partner {partner_code, name, is_customer, is_supplier})
//   (:Document {doc_id, doc_type, doc_date, status})
//
// Relaciones:
//   (:Batch)-[:OF_ITEM]->(:Item)        (:Serial)-[:OF_ITEM]->(:Item)
//   (:Partner)-[:SUPPLIED]->(:Document) documento de entrada de un proveedor
//   (:Document)-[:SHIPPED_TO]->(:Partner) documento de salida a un cliente
//   (:Document)-[:INVOLVES]->(:Partner) otros tipos (devoluciones, etc.)
//   (:Document)-[:MOVED {line_no, qty, warehouse}]->(:Batch)   qty > 0 entra, < 0 sale
//   (:Document)-[:MOVED {line_no, qty, warehouse}]->(:Serial)
//   (:Document)-[:AT]->(:Warehouse)
// =====================================================================

// ---------------------------------------------------------------------
// 1. Restricciones e índices (los crea también el cargador)
// ---------------------------------------------------------------------
CREATE CONSTRAINT item_code_178823      IF NOT EXISTS FOR (n:Item)      REQUIRE n.item_code IS UNIQUE;
CREATE CONSTRAINT batch_id_178823       IF NOT EXISTS FOR (n:Batch)     REQUIRE n.batch_id IS UNIQUE;
CREATE CONSTRAINT serial_id_178823      IF NOT EXISTS FOR (n:Serial)    REQUIRE n.serial_id IS UNIQUE;
CREATE CONSTRAINT warehouse_id_178823   IF NOT EXISTS FOR (n:Warehouse) REQUIRE n.warehouse_id IS UNIQUE;
CREATE CONSTRAINT partner_code_178823   IF NOT EXISTS FOR (n:Partner)   REQUIRE n.partner_code IS UNIQUE;
CREATE CONSTRAINT doc_id_178823         IF NOT EXISTS FOR (n:Document)  REQUIRE n.doc_id IS UNIQUE;
CREATE INDEX batch_number_178823        IF NOT EXISTS FOR (n:Batch)     ON (n.item_code, n.batch_number);

// ---------------------------------------------------------------------
// 2. Trazabilidad hacia ADELANTE: ¿a qué clientes llegó el lote?
//    Parámetros: :param item => 'MED-001'; :param lote => 'L-2026-01';
// ---------------------------------------------------------------------
MATCH (b:Batch {item_code: $item, batch_number: $lote})<-[m:MOVED]-(d:Document {status: 'PUBLICADO'})
      -[:SHIPPED_TO]->(c:Partner)
WHERE m.qty < 0
RETURN c.partner_code AS cliente, c.name AS nombre, sum(-m.qty) AS cantidad, collect(d.doc_id) AS documentos
ORDER BY cantidad DESC;

// ---------------------------------------------------------------------
// 3. Trazabilidad hacia ATRÁS: ¿de qué proveedor vino el lote?
// ---------------------------------------------------------------------
MATCH (p:Partner)-[:SUPPLIED]->(d:Document)-[m:MOVED]->(b:Batch {item_code: $item, batch_number: $lote})
WHERE m.qty > 0
RETURN p.partner_code AS proveedor, p.name AS nombre, d.doc_id AS documento, d.doc_date AS fecha, m.qty AS cantidad;

// ---------------------------------------------------------------------
// 4. Recall por proveedor: todos los clientes que recibieron cualquier
//    lote suministrado por un proveedor.  :param proveedor => 'PROV-01';
// ---------------------------------------------------------------------
MATCH (p:Partner {partner_code: $proveedor})-[:SUPPLIED]->(:Document)-[:MOVED]->(b:Batch)
MATCH (b)<-[m:MOVED]-(d:Document {status: 'PUBLICADO'})-[:SHIPPED_TO]->(c:Partner)
WHERE m.qty < 0
RETURN b.item_code AS articulo, b.batch_number AS lote, c.partner_code AS cliente, sum(-m.qty) AS cantidad
ORDER BY articulo, lote, cliente;

// ---------------------------------------------------------------------
// 5. Clientes expuestos a lotes que vencen en los próximos 30 días
// ---------------------------------------------------------------------
MATCH (b:Batch)<-[m:MOVED]-(d:Document {status: 'PUBLICADO'})-[:SHIPPED_TO]->(c:Partner)
WHERE m.qty < 0 AND b.expiry_date <= date() + duration({days: 30})
RETURN c.name AS cliente, b.item_code AS articulo, b.batch_number AS lote, b.expiry_date AS caducidad, sum(-m.qty) AS cantidad
ORDER BY caducidad;

// ---------------------------------------------------------------------
// 6. Historia completa de un número de serie (camino en el tiempo)
//    :param serie => 'SN-0003';
// ---------------------------------------------------------------------
MATCH (s:Serial {item_code: $item, serial: $serie})<-[m:MOVED]-(d:Document)-[:AT]->(w:Warehouse)
OPTIONAL MATCH (d)-[:SHIPPED_TO|INVOLVES]->(c:Partner)
OPTIONAL MATCH (prov:Partner)-[:SUPPLIED]->(d)
RETURN d.doc_id AS documento, d.doc_type AS tipo, d.doc_date AS fecha, w.code AS almacen,
       CASE WHEN m.qty > 0 THEN 'ENTRADA' ELSE 'SALIDA' END AS sentido,
       coalesce(c.partner_code, prov.partner_code) AS socio
ORDER BY d.doc_id, m.line_no;

// ---------------------------------------------------------------------
// 7. Grafo visual de un lote (para Neo4j Browser / Bloom)
// ---------------------------------------------------------------------
MATCH path = (p:Partner)-[:SUPPLIED|SHIPPED_TO*0..1]-(d:Document)-[:MOVED]->(b:Batch {item_code: $item, batch_number: $lote})
RETURN path;
