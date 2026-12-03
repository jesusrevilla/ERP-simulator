"""
Integración PostgreSQL -> Neo4j del módulo Business Partners.

Autor: Diego (INFERNUSRT23) - 182735

Lee el esquema relacional ``bp`` (fuente de verdad) y lo proyecta como
Knowledge Graph en Neo4j para que los agentes respondan preguntas de
relaciones: ¿qué pedidos de cliente dependen de un proveedor bloqueado?,
¿qué artículos tienen una sola fuente?, ¿qué proveedor surte a qué cliente?

Uso:
    # PostgreSQL -> Neo4j (variables PG* y NEO4J_* en el entorno)
    python bp_graph_182735.py

    # Solo exportar la foto de PostgreSQL a JSON (sin Neo4j)
    python bp_graph_182735.py --export-json snapshot.json

    # Sin servidores: generar sentencias desde un JSON y mostrarlas
    python bp_graph_182735.py --offline-json snapshot.json --dry-run

Etiquetas con prefijo ``DL`` y propiedad ``scope='182735'`` para no
mezclarse con nodos de otros componentes que compartan la misma base Neo4j.
El script es autónomo: solo necesita el esquema ``bp`` de PostgreSQL.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

SCOPE = "182735"

# ---------------------------------------------------------------------------
# 1. Extracción desde PostgreSQL
# ---------------------------------------------------------------------------
SNAPSHOT_QUERIES: dict[str, str] = {
    "partners": """
        SELECT p.card_code, p.card_name, p.card_type, p.status, p.currency_code,
               p.blocked_all, p.blocked_sales, p.blocked_purchases, p.block_reason,
               s.can_sell_to, s.can_buy_from, s.sales_reason, s.purchase_reason,
               g.group_name
        FROM bp.business_partners p
        JOIN bp.partner_groups g ON g.group_code = p.group_code
        JOIN bp.vw_partner_status s ON s.card_code = p.card_code
        ORDER BY p.card_code
    """,
    "supplier_rules": """
        SELECT r.card_code, r.item_code, r.is_preferred, r.lead_time_days, r.moq,
               r.order_multiple, r.unit_price, r.currency_code, r.requires_coa
        FROM bp.supplier_item_rules r
        ORDER BY r.item_code, r.card_code
    """,
    "certificates": """
        SELECT c.coa_id, c.card_code, c.item_code, c.lot_number, c.coa_status, c.issued_at
        FROM bp.supplier_certificates c
        ORDER BY c.coa_id
    """,
    "customer_orders": """
        SELECT o.customer_order_id, o.card_code, o.order_status, o.delivery_window_start,
               o.delivery_window_end, o.total_amount, o.currency_code,
               COALESCE(v.delivery_risk, 'CERRADO') AS delivery_risk
        FROM bp.customer_orders o
        LEFT JOIN bp.vw_open_orders_delivery v USING (customer_order_id)
        ORDER BY o.customer_order_id
    """,
    "order_lines": """
        SELECT customer_order_id, line_no, item_code, quantity, unit_price
        FROM bp.customer_order_lines
        ORDER BY customer_order_id, line_no
    """,
    "purchase_orders": """
        SELECT po_id, card_code, item_code, quantity, po_status, source,
               expected_delivery, received_date,
               (received_date IS NOT NULL AND received_date <= expected_delivery) AS on_time
        FROM bp.purchase_orders
        ORDER BY po_id
    """,
}


def _to_jsonable(value: Any) -> Any:
    """Convierte tipos de psycopg2 (Decimal, date) a tipos que Neo4j/JSON aceptan."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def fetch_snapshot(conn) -> dict[str, list[dict[str, Any]]]:
    """Ejecuta SNAPSHOT_QUERIES y regresa {nombre: [fila, ...]}."""
    snapshot: dict[str, list[dict[str, Any]]] = {}
    with conn.cursor() as cur:
        for name, sql in SNAPSHOT_QUERIES.items():
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            snapshot[name] = [
                {c: _to_jsonable(v) for c, v in zip(cols, row)} for row in cur.fetchall()
            ]
    return snapshot


def connect_postgres():
    import psycopg2  # importación diferida: las pruebas offline no la necesitan

    return psycopg2.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", "postgres"),
        dbname=os.getenv("PGDATABASE", "erp_bp"),
    )


# ---------------------------------------------------------------------------
# 2. Transformación a sentencias Cypher (función pura, probada con pytest)
# ---------------------------------------------------------------------------
CONSTRAINTS = [
    "CREATE CONSTRAINT dl_partner_code IF NOT EXISTS FOR (n:DLPartner) REQUIRE n.card_code IS UNIQUE",
    "CREATE CONSTRAINT dl_item_code IF NOT EXISTS FOR (n:DLItem) REQUIRE n.item_code IS UNIQUE",
    "CREATE CONSTRAINT dl_coa_id IF NOT EXISTS FOR (n:DLCertificate) REQUIRE n.coa_id IS UNIQUE",
    "CREATE CONSTRAINT dl_so_id IF NOT EXISTS FOR (n:DLCustomerOrder) REQUIRE n.order_id IS UNIQUE",
    "CREATE CONSTRAINT dl_po_id IF NOT EXISTS FOR (n:DLPurchaseOrder) REQUIRE n.po_id IS UNIQUE",
]

RESET = "MATCH (n) WHERE n.scope = $scope DETACH DELETE n"

MERGE_PARTNERS = """
UNWIND $rows AS row
MERGE (p:DLPartner {card_code: row.card_code})
SET p.name = row.card_name, p.type = row.card_type, p.status = row.status,
    p.group = row.group_name, p.currency = row.currency_code,
    p.can_sell = row.can_sell_to, p.can_buy = row.can_buy_from,
    p.blocked = (row.blocked_all OR row.blocked_sales OR row.blocked_purchases),
    p.block_reason = row.block_reason, p.scope = $scope
"""

MERGE_ITEMS = """
UNWIND $rows AS code
MERGE (i:DLItem {item_code: code})
SET i.scope = $scope
"""

MERGE_SUPPLIES = """
UNWIND $rows AS row
MATCH (p:DLPartner {card_code: row.card_code})
MATCH (i:DLItem {item_code: row.item_code})
MERGE (p)-[s:SUPPLIES]->(i)
SET s.preferred = row.is_preferred, s.lead_time_days = row.lead_time_days,
    s.moq = row.moq, s.order_multiple = row.order_multiple,
    s.unit_price = row.unit_price, s.currency = row.currency_code,
    s.requires_coa = row.requires_coa
"""

MERGE_CERTIFICATES = """
UNWIND $rows AS row
MATCH (p:DLPartner {card_code: row.card_code})
MATCH (i:DLItem {item_code: row.item_code})
MERGE (c:DLCertificate {coa_id: row.coa_id})
SET c.lot = row.lot_number, c.status = row.coa_status, c.issued_at = date(row.issued_at),
    c.scope = $scope
MERGE (p)-[:ISSUED]->(c)
MERGE (c)-[:CERTIFIES]->(i)
"""

MERGE_CUSTOMER_ORDERS = """
UNWIND $rows AS row
MATCH (p:DLPartner {card_code: row.card_code})
MERGE (o:DLCustomerOrder {order_id: row.customer_order_id})
SET o.status = row.order_status, o.window_start = date(row.delivery_window_start),
    o.window_end = date(row.delivery_window_end), o.total = row.total_amount,
    o.currency = row.currency_code, o.risk = row.delivery_risk, o.scope = $scope
MERGE (p)-[:PLACED]->(o)
"""

MERGE_ORDER_LINES = """
UNWIND $rows AS row
MATCH (o:DLCustomerOrder {order_id: row.customer_order_id})
MATCH (i:DLItem {item_code: row.item_code})
MERGE (o)-[r:REQUESTS {line_no: row.line_no}]->(i)
SET r.quantity = row.quantity, r.unit_price = row.unit_price
"""

MERGE_PURCHASE_ORDERS = """
UNWIND $rows AS row
MATCH (p:DLPartner {card_code: row.card_code})
MATCH (i:DLItem {item_code: row.item_code})
MERGE (po:DLPurchaseOrder {po_id: row.po_id})
SET po.status = row.po_status, po.quantity = row.quantity, po.source = row.source,
    po.expected = date(row.expected_delivery),
    po.received = CASE WHEN row.received_date IS NULL THEN null ELSE date(row.received_date) END,
    po.on_time = row.on_time, po.scope = $scope
MERGE (p)-[:FULFILLS]->(po)
MERGE (po)-[:FOR_ITEM]->(i)
"""

def collect_items(snapshot: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Artículos mencionados en cualquier tabla (sin repetir, ordenados)."""
    items: set[str] = set()
    for key in ("supplier_rules", "certificates", "order_lines", "purchase_orders"):
        items.update(row["item_code"] for row in snapshot.get(key, []))
    return sorted(items)


def build_statements(snapshot: dict[str, list[dict[str, Any]]], reset: bool = True
                     ) -> list[tuple[str, dict[str, Any]]]:
    """Regresa la lista ordenada de (cypher, parámetros) a ejecutar."""
    missing = set(SNAPSHOT_QUERIES) - set(snapshot)
    if missing:
        raise ValueError(f"Faltan secciones en la foto de datos: {sorted(missing)}")

    statements: list[tuple[str, dict[str, Any]]] = [(c, {}) for c in CONSTRAINTS]
    if reset:
        statements.append((RESET, {"scope": SCOPE}))
    plan = [
        (MERGE_PARTNERS, snapshot["partners"]),
        (MERGE_ITEMS, collect_items(snapshot)),
        (MERGE_SUPPLIES, snapshot["supplier_rules"]),
        (MERGE_CERTIFICATES, snapshot["certificates"]),
        (MERGE_CUSTOMER_ORDERS, snapshot["customer_orders"]),
        (MERGE_ORDER_LINES, snapshot["order_lines"]),
        (MERGE_PURCHASE_ORDERS, snapshot["purchase_orders"]),
    ]
    for cypher, rows in plan:
        statements.append((cypher, {"rows": rows, "scope": SCOPE}))
    return statements


# ---------------------------------------------------------------------------
# 3. Carga y verificación en Neo4j
# ---------------------------------------------------------------------------
VERIFY = """
MATCH (n) WHERE n.scope = $scope
RETURN labels(n)[0] AS label, count(*) AS total
ORDER BY label
"""


def load_into_neo4j(statements: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    from neo4j import GraphDatabase  # importación diferida

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USERNAME", os.getenv("NEO4J_USER", "neo4j"))
    password = os.getenv("NEO4J_PASSWORD", "password")
    database = os.getenv("NEO4J_DATABASE", "neo4j")

    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        with driver.session(database=database) as session:
            for cypher, params in statements:
                session.run(cypher, params).consume()
            return [dict(r) for r in session.run(VERIFY, {"scope": SCOPE})]


def split_cypher_file(text: str) -> list[str]:
    """Separa un archivo .cypher en consultas (ignora comentarios //)."""
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("//")]
    return [q.strip() for q in "\n".join(lines).split(";") if q.strip()]


def run_cypher_file(path: Path) -> int:
    """Ejecuta cada consulta del archivo y muestra hasta 10 filas (evidencia)."""
    from neo4j import GraphDatabase

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USERNAME", os.getenv("NEO4J_USER", "neo4j"))
    password = os.getenv("NEO4J_PASSWORD", "password")
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    queries = split_cypher_file(path.read_text(encoding="utf-8"))
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        with driver.session(database=database) as session:
            for n, query in enumerate(queries, start=1):
                records = list(session.run(query))
                print(f"\n== C{n} ({len(records)} filas)")
                for rec in records[:10]:
                    row = {k: (v if isinstance(v, (str, int, float, bool, list, type(None))) else str(v))
                           for k, v in rec.items()}
                    print("  ", json.dumps(row, ensure_ascii=False, default=str)[:300])
    print(f"\nOK: {len(queries)} consultas Cypher ejecutadas")
    return 0


def expected_counts(snapshot: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    return {
        "DLCertificate": len(snapshot["certificates"]),
        "DLCustomerOrder": len(snapshot["customer_orders"]),
        "DLItem": len(collect_items(snapshot)),
        "DLPartner": len(snapshot["partners"]),
        "DLPurchaseOrder": len(snapshot["purchase_orders"]),
    }


# ---------------------------------------------------------------------------
# 4. CLI
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Business Partners PostgreSQL -> Neo4j (182735)")
    parser.add_argument("--offline-json", type=Path, help="Leer la foto de datos desde un JSON")
    parser.add_argument("--export-json", type=Path, help="Guardar la foto de PostgreSQL en un JSON")
    parser.add_argument("--dry-run", action="store_true", help="No conectar a Neo4j; solo mostrar el plan")
    parser.add_argument("--no-reset", action="store_true", help="No borrar nodos previos con scope 182735")
    parser.add_argument("--queries", type=Path, help="Ejecutar un archivo .cypher contra Neo4j y salir")
    args = parser.parse_args(argv)

    if args.queries:
        return run_cypher_file(args.queries)

    if args.offline_json:
        snapshot = json.loads(args.offline_json.read_text(encoding="utf-8"))
    else:
        with connect_postgres() as conn:
            snapshot = fetch_snapshot(conn)

    if args.export_json:
        args.export_json.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Foto de datos guardada en {args.export_json}")

    statements = build_statements(snapshot, reset=not args.no_reset)
    expected = expected_counts(snapshot)
    print("Nodos esperados:", json.dumps(expected, ensure_ascii=False))

    if args.dry_run or args.export_json and not args.offline_json and os.getenv("NEO4J_URI") is None:
        print(f"Plan de carga: {len(statements)} sentencias Cypher (no se conectó a Neo4j)")
        return 0

    result = load_into_neo4j(statements)
    actual = {r["label"]: r["total"] for r in result}
    print("Nodos cargados:", json.dumps(actual, ensure_ascii=False))
    if actual != expected:
        print("ERROR: los conteos en Neo4j no coinciden con PostgreSQL", file=sys.stderr)
        return 1
    print("OK: Neo4j coincide con PostgreSQL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
