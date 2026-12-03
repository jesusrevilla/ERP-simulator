"""Carga el grafo de trazabilidad de inventario (PostgreSQL -> Neo4j).

Autor: 178823

Lee los catálogos y movimientos del esquema `erp` y los escribe en Neo4j
con MERGE, así que se puede ejecutar varias veces sin duplicar nodos.

Uso:
    python load_trazabilidad_178823.py --dry-run          # solo extrae y muestra conteos
    python load_trazabilidad_178823.py                    # carga a Neo4j
    python load_trazabilidad_178823.py --verify           # carga y valida el lote de ejemplo

Variables de entorno:
    PG_DSN          (default: "dbname=erp_test_178823")
    NEO4J_URI       (default: "bolt://localhost:7687")
    NEO4J_USER      (default: "neo4j")
    NEO4J_PASSWORD  (default: "testpassword123")
"""

from __future__ import annotations

import argparse
import os
import sys

import psycopg
from psycopg.rows import dict_row

# ---------------------------------------------------------------------------
# Extracción (PostgreSQL)
# ---------------------------------------------------------------------------
EXTRACT = {
    "items": """
        SELECT item_code, description, batch_managed, serial_managed
        FROM erp.item WHERE is_inventory_item""",
    "warehouses": """
        SELECT warehouse_id, code, name, type::text AS type FROM erp.warehouse""",
    "partners": """
        SELECT partner_code, name, is_customer, is_supplier FROM erp.business_partner""",
    "batches": """
        SELECT batch_id, item_code, batch_number, expiry_date FROM erp.batch""",
    "serials": """
        SELECT serial_id, item_code, serial, status::text AS status FROM erp.serial_number""",
    "documents": """
        SELECT d.doc_id, d.doc_type::text AS doc_type, d.doc_date, d.status::text AS status,
               o.partner_code
        FROM erp.inventory_doc d
        LEFT JOIN erp.inventory_doc_origin o ON o.doc_id = d.doc_id""",
    "batch_moves": """
        SELECT l.doc_id, l.line_no, l.batch_id, l.qty_base AS qty, w.code AS warehouse
        FROM erp.inventory_doc_line l
        JOIN erp.warehouse w ON w.warehouse_id = l.warehouse_id
        WHERE l.batch_id IS NOT NULL""",
    "serial_moves": """
        SELECT l.doc_id, l.line_no, ls.serial_id, sign(l.qty_base) AS qty, w.code AS warehouse
        FROM erp.inventory_doc_line_serial ls
        JOIN erp.inventory_doc_line l ON l.line_id = ls.line_id
        JOIN erp.warehouse w ON w.warehouse_id = l.warehouse_id""",
    "doc_warehouses": """
        SELECT DISTINCT doc_id, warehouse_id FROM erp.inventory_doc_line""",
}


def _plain(value):
    """Convierte Decimal/fecha a tipos que el driver de Neo4j acepta."""
    from decimal import Decimal

    if isinstance(value, Decimal):
        return float(value)
    return value


def extract(dsn: str) -> dict[str, list[dict]]:
    data: dict[str, list[dict]] = {}
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        for name, sql in EXTRACT.items():
            rows = conn.execute(sql).fetchall()
            data[name] = [{k: _plain(v) for k, v in r.items()} for r in rows]
    return data


# ---------------------------------------------------------------------------
# Carga (Neo4j)
# ---------------------------------------------------------------------------
CONSTRAINTS = [
    "CREATE CONSTRAINT item_code_178823 IF NOT EXISTS FOR (n:Item) REQUIRE n.item_code IS UNIQUE",
    "CREATE CONSTRAINT batch_id_178823 IF NOT EXISTS FOR (n:Batch) REQUIRE n.batch_id IS UNIQUE",
    "CREATE CONSTRAINT serial_id_178823 IF NOT EXISTS FOR (n:Serial) REQUIRE n.serial_id IS UNIQUE",
    "CREATE CONSTRAINT warehouse_id_178823 IF NOT EXISTS FOR (n:Warehouse) REQUIRE n.warehouse_id IS UNIQUE",
    "CREATE CONSTRAINT partner_code_178823 IF NOT EXISTS FOR (n:Partner) REQUIRE n.partner_code IS UNIQUE",
    "CREATE CONSTRAINT doc_id_178823 IF NOT EXISTS FOR (n:Document) REQUIRE n.doc_id IS UNIQUE",
    "CREATE INDEX batch_number_178823 IF NOT EXISTS FOR (n:Batch) ON (n.item_code, n.batch_number)",
]

LOAD = [
    ("items", """
        UNWIND $rows AS r
        MERGE (n:Item {item_code: r.item_code})
        SET n.description = r.description, n.batch_managed = r.batch_managed,
            n.serial_managed = r.serial_managed"""),
    ("warehouses", """
        UNWIND $rows AS r
        MERGE (n:Warehouse {warehouse_id: r.warehouse_id})
        SET n.code = r.code, n.name = r.name, n.type = r.type"""),
    ("partners", """
        UNWIND $rows AS r
        MERGE (n:Partner {partner_code: r.partner_code})
        SET n.name = r.name, n.is_customer = r.is_customer, n.is_supplier = r.is_supplier"""),
    ("batches", """
        UNWIND $rows AS r
        MERGE (n:Batch {batch_id: r.batch_id})
        SET n.item_code = r.item_code, n.batch_number = r.batch_number, n.expiry_date = r.expiry_date
        WITH n, r MATCH (i:Item {item_code: r.item_code}) MERGE (n)-[:OF_ITEM]->(i)"""),
    ("serials", """
        UNWIND $rows AS r
        MERGE (n:Serial {serial_id: r.serial_id})
        SET n.item_code = r.item_code, n.serial = r.serial, n.status = r.status
        WITH n, r MATCH (i:Item {item_code: r.item_code}) MERGE (n)-[:OF_ITEM]->(i)"""),
    ("documents", """
        UNWIND $rows AS r
        MERGE (d:Document {doc_id: r.doc_id})
        SET d.doc_type = r.doc_type, d.doc_date = r.doc_date, d.status = r.status
        WITH d, r WHERE r.partner_code IS NOT NULL
        MATCH (p:Partner {partner_code: r.partner_code})
        FOREACH (_ IN CASE WHEN r.doc_type = 'ENTRADA' THEN [1] ELSE [] END | MERGE (p)-[:SUPPLIED]->(d))
        FOREACH (_ IN CASE WHEN r.doc_type = 'SALIDA'  THEN [1] ELSE [] END | MERGE (d)-[:SHIPPED_TO]->(p))
        FOREACH (_ IN CASE WHEN NOT r.doc_type IN ['ENTRADA', 'SALIDA'] THEN [1] ELSE [] END |
                 MERGE (d)-[:INVOLVES]->(p))"""),
    ("doc_warehouses", """
        UNWIND $rows AS r
        MATCH (d:Document {doc_id: r.doc_id}), (w:Warehouse {warehouse_id: r.warehouse_id})
        MERGE (d)-[:AT]->(w)"""),
    ("batch_moves", """
        UNWIND $rows AS r
        MATCH (d:Document {doc_id: r.doc_id}), (b:Batch {batch_id: r.batch_id})
        MERGE (d)-[m:MOVED {line_no: r.line_no}]->(b)
        SET m.qty = r.qty, m.warehouse = r.warehouse"""),
    ("serial_moves", """
        UNWIND $rows AS r
        MATCH (d:Document {doc_id: r.doc_id}), (s:Serial {serial_id: r.serial_id})
        MERGE (d)-[m:MOVED {line_no: r.line_no}]->(s)
        SET m.qty = r.qty, m.warehouse = r.warehouse"""),
]

VERIFY_FORWARD = """
MATCH (b:Batch {item_code: $item, batch_number: $lote})<-[m:MOVED]-(d:Document {status: 'PUBLICADO'})
      -[:SHIPPED_TO]->(c:Partner)
WHERE m.qty < 0
RETURN c.partner_code AS cliente, sum(-m.qty) AS cantidad ORDER BY cliente"""

VERIFY_BACKWARD = """
MATCH (p:Partner)-[:SUPPLIED]->(:Document)-[m:MOVED]->(b:Batch {item_code: $item, batch_number: $lote})
WHERE m.qty > 0
RETURN DISTINCT p.partner_code AS proveedor"""


def load(data: dict[str, list[dict]], uri: str, user: str, password: str) -> None:
    from neo4j import GraphDatabase

    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            for stmt in CONSTRAINTS:
                session.run(stmt).consume()
            for name, cypher in LOAD:
                session.run(cypher, rows=data[name]).consume()
                print(f"  cargado {name}: {len(data[name])}")


def verify(uri: str, user: str, password: str) -> bool:
    """Valida el grafo contra los datos semilla de 10_seed_178823.sql."""
    from neo4j import GraphDatabase

    params = {"item": "MED-001", "lote": "L-2026-01"}
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        with driver.session() as session:
            forward = [(r["cliente"], r["cantidad"]) for r in session.run(VERIFY_FORWARD, params)]
            backward = [r["proveedor"] for r in session.run(VERIFY_BACKWARD, params)]
    print(f"  hacia adelante L-2026-01: {forward}")
    print(f"  hacia atrás   L-2026-01: {backward}")
    ok = forward == [("CLI-01", 30.0), ("CLI-02", 20.0)] and backward == ["PROV-01"]
    print("  VERIFICACIÓN:", "PASA" if ok else "FALLA")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="solo extraer de PostgreSQL y mostrar conteos")
    parser.add_argument("--verify", action="store_true", help="validar el grafo con el lote de ejemplo")
    args = parser.parse_args()

    dsn = os.getenv("PG_DSN", "dbname=erp_test_178823")
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "testpassword123")

    print("Extrayendo de PostgreSQL...")
    data = extract(dsn)
    for name, rows in data.items():
        print(f"  {name}: {len(rows)}")
    if args.dry_run:
        return 0

    print(f"Cargando a Neo4j ({uri})...")
    load(data, uri, user, password)
    if args.verify:
        return 0 if verify(uri, user, password) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
