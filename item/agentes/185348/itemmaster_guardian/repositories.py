"""Acceso a datos del ItemMaster Guardian: PostgreSQL, Neo4j (BOM) y MongoDB (bitácora).

Variables de entorno:
    PG_DSN       default "host=localhost port=5432 dbname=erp_item_185348 user=postgres password=postgres"
    NEO4J_URI    si está definida, la BOM también se publica y consulta en Neo4j
    NEO4J_USER / NEO4J_PASSWORD
    MONGO_URI    si no está definida, la bitácora va a evidencias/decisiones_185348.jsonl
    MONGO_DB     default "erp_simulator"
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg2
import psycopg2.extras

DEFAULT_DSN = "host=localhost port=5432 dbname=erp_item_185348 user=postgres password=postgres"
AGENT_ID = "itemmaster-guardian-185348"
COLLECTION = "item_guardian_decisions_185348"
EVIDENCE_DIR = Path(__file__).resolve().parent.parent / "evidencias"


def json_default(o):
    if isinstance(o, Decimal):
        return float(o)
    if isinstance(o, datetime):
        return o.isoformat()
    if isinstance(o, set):
        return sorted(o)
    return str(o)


class PgRepository:
    def __init__(self, dsn: str | None = None):
        self.conn = psycopg2.connect(dsn or os.getenv("PG_DSN", DEFAULT_DSN))

    def close(self):
        self.conn.close()

    def rows(self, sql, params=()):
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

    def execute(self, sql, params=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
        self.conn.commit()

    # --- maestro
    def items(self) -> dict[str, dict]:
        rows = self.rows("""
            SELECT i.ItemID AS item_id, i.SKU AS sku, i.ItemName AS name, i.LifecycleStatus AS status,
                   i.BaseUoM AS uom, i.ProcurementType AS procurement, i.StandardCost AS cost,
                   i.SafetyStock AS safety_stock, i.ReorderPoint AS reorder_point,
                   i.EarlyWarningThreshold AS early_warning, i.QualityHold AS quality_hold,
                   COALESCE((SELECT SUM(QuantityAvailable) FROM Inventory_Stock s WHERE s.ItemID = i.ItemID), 0) AS stock,
                   EXISTS (SELECT 1 FROM Item_Supplier x JOIN Supplier p USING (SupplierID)
                           WHERE x.ItemID = i.ItemID AND x.IsApproved AND p.IsActive) AS approved_supplier,
                   EXISTS (SELECT 1 FROM Inventory_Transaction t WHERE t.ItemID = i.ItemID) AS has_movements
            FROM Item_Master i ORDER BY i.SKU""")
        return {r["sku"]: r for r in rows}

    def bom_edges(self) -> list[tuple[str, str, float]]:
        return [(r["parent"], r["component"], float(r["quantity"])) for r in self.rows("""
            SELECT p.SKU AS parent, c.SKU AS component, b.Quantity AS quantity
            FROM Bill_Of_Materials b
            JOIN Item_Master p ON p.ItemID = b.ParentItemID
            JOIN Item_Master c ON c.ItemID = b.ComponentItemID
            ORDER BY 1, 2""")]

    def preferred_supplier(self, sku: str) -> dict | None:
        rows = self.rows("""
            SELECT p.SupplierCode AS supplier, x.LeadTimeDays AS lead_time, x.MinOrderQty AS min_order_qty,
                   x.IsApproved AS approved
            FROM Item_Supplier x JOIN Supplier p USING (SupplierID) JOIN Item_Master i USING (ItemID)
            WHERE i.SKU = %s
            ORDER BY x.IsPreferred DESC, x.IsApproved DESC, x.LeadTimeDays
            LIMIT 1""", (sku,))
        return rows[0] if rows else None

    def daily_demand(self, sku: str, days: int = 120) -> list[float]:
        return [float(r["qty"]) for r in self.rows("""
            SELECT d::date AS day, COALESCE(SUM(t.Quantity), 0) AS qty
            FROM generate_series(current_date - %s, current_date - 1, interval '1 day') AS d
            LEFT JOIN Inventory_Transaction t
                   ON t.TransactionDate::date = d::date AND t.Effect = 'SUBTRACT'
                  AND t.ItemID = (SELECT ItemID FROM Item_Master WHERE SKU = %s)
            GROUP BY d ORDER BY d""", (days, sku))]

    def stock_at(self, sku: str, warehouse: str) -> float:
        rows = self.rows("""SELECT s.QuantityAvailable AS q FROM Inventory_Stock s JOIN Item_Master i USING (ItemID)
                            WHERE i.SKU = %s AND s.Warehouse = %s""", (sku, warehouse))
        return float(rows[0]["q"]) if rows else 0.0

    def warehouses(self) -> dict[str, bool]:
        return {r["code"]: r["active"] for r in
                self.rows("SELECT WarehouseCode AS code, IsActive AS active FROM Warehouse_Catalog")}

    # --- acciones
    def change_status(self, sku: str, new_status: str, reason: str) -> None:
        with self.conn.cursor() as cur:
            cur.execute("""INSERT INTO Item_Lifecycle_Log (ItemID, FromStatus, ToStatus, Reason)
                           SELECT ItemID, LifecycleStatus, %s, %s FROM Item_Master WHERE SKU = %s""",
                        (new_status, reason, sku))
            cur.execute("""UPDATE Item_Master SET LifecycleStatus = %s, StatusChangedAt = now(),
                           ReorderPoint = CASE WHEN %s = 'Obsoleto' THEN 0 ELSE ReorderPoint END,
                           EarlyWarningThreshold = CASE WHEN %s = 'Obsoleto' THEN 0 ELSE EarlyWarningThreshold END
                           WHERE SKU = %s""", (new_status, new_status, new_status, sku))
        self.conn.commit()

    def replace_component(self, old: str, new: str, parents: list[str]) -> int:
        with self.conn.cursor() as cur:
            cur.execute("""UPDATE Bill_Of_Materials b SET ComponentItemID = n.ItemID
                           FROM Item_Master o, Item_Master n, Item_Master p
                           WHERE o.SKU = %s AND n.SKU = %s AND p.SKU = ANY(%s)
                             AND b.ComponentItemID = o.ItemID AND b.ParentItemID = p.ItemID""",
                        (old, new, parents))
            n = cur.rowcount
        self.conn.commit()
        return n

    def insert_bom(self, parent: str, component: str, qty: float) -> None:
        self.execute("""INSERT INTO Bill_Of_Materials (ParentItemID, ComponentItemID, Quantity)
                        SELECT p.ItemID, c.ItemID, %s FROM Item_Master p, Item_Master c
                        WHERE p.SKU = %s AND c.SKU = %s""", (qty, parent, component))

    def upsert_supplier_link(self, sku, supplier, lead_time, moq, approved) -> None:
        with self.conn.cursor() as cur:
            cur.execute("UPDATE Item_Supplier SET IsPreferred = FALSE WHERE ItemID = (SELECT ItemID FROM Item_Master WHERE SKU = %s)", (sku,))
            cur.execute("""INSERT INTO Item_Supplier (ItemID, SupplierID, LeadTimeDays, MinOrderQty, IsApproved, IsPreferred)
                           SELECT i.ItemID, s.SupplierID, %s, %s, %s, TRUE FROM Item_Master i, Supplier s
                           WHERE i.SKU = %s AND s.SupplierCode = %s
                           ON CONFLICT (ItemID, SupplierID) DO UPDATE
                           SET LeadTimeDays = EXCLUDED.LeadTimeDays, MinOrderQty = EXCLUDED.MinOrderQty,
                               IsApproved = EXCLUDED.IsApproved, IsPreferred = TRUE, LinkedAt = now()""",
                        (lead_time, moq, approved, sku, supplier))
        self.conn.commit()

    def save_policy(self, sku: str, climb, old_rop, old_ewt) -> None:
        with self.conn.cursor() as cur:
            cur.execute("""UPDATE Item_Master SET ReorderPoint = %s, EarlyWarningThreshold = %s WHERE SKU = %s""",
                        (climb.best.reorder_point, climb.early_warning, sku))
            cur.execute("""INSERT INTO Item_Policy_History (ItemID, LeadTimeDays, OldReorderPoint, NewReorderPoint,
                               OldEarlyWarning, NewEarlyWarning, CostBefore, CostAfter, FillRateBefore, FillRateAfter, Iterations)
                           SELECT ItemID, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s FROM Item_Master WHERE SKU = %s""",
                        (climb.lead_time, old_rop, climb.best.reorder_point, old_ewt, climb.early_warning,
                         climb.start.cost, climb.best.cost, climb.start.fill_rate, climb.best.fill_rate,
                         climb.iterations, sku))
        self.conn.commit()

    def open_alert(self, sku: str | None, alert_type: str, severity: str, message: str) -> None:
        self.execute("""INSERT INTO Guardian_Alert (ItemID, AlertType, Severity, Message)
                        VALUES ((SELECT ItemID FROM Item_Master WHERE SKU = %s), %s, %s, %s)
                        ON CONFLICT (ItemID, AlertType) WHERE Status = 'ABIERTA'
                        DO UPDATE SET Message = EXCLUDED.Message, Severity = EXCLUDED.Severity, CreatedAt = now()""",
                     (sku, alert_type, severity, message))

    def close_alerts(self, sku: str, keep: set[str]) -> None:
        self.execute("""UPDATE Guardian_Alert SET Status = 'CERRADA'
                        WHERE Status = 'ABIERTA' AND ItemID = (SELECT ItemID FROM Item_Master WHERE SKU = %s)
                          AND NOT (AlertType = ANY(%s))""", (sku, list(keep) or [""]))

    def execute_movement(self, kind: str, sku: str, qty: float, origin: str | None, dest: str | None,
                         user: str) -> int:
        """Entrada / Salida / Transferencia en una sola transacción ACID (el trigger del esquema mueve el stock)."""
        try:
            with self.conn.cursor() as cur:
                cur.execute("INSERT INTO Inventory_Movements (MovementType, RequestedBy) VALUES (%s, %s) RETURNING MovementID",
                            (kind, user))
                mov = cur.fetchone()[0]
                legs = []
                if kind in ("SALIDA", "TRANSFERENCIA"):
                    legs.append(("SUBTRACT", origin))
                if kind in ("ENTRADA", "TRANSFERENCIA"):
                    legs.append(("ADD", dest))
                for effect, wh in legs:
                    cur.execute("""INSERT INTO Inventory_Transaction (MovementID, ItemID, Effect, Quantity, WarehouseAffected)
                                   SELECT %s, ItemID, %s, %s, %s FROM Item_Master WHERE SKU = %s""",
                                (mov, effect, qty, wh, sku))
            self.conn.commit()
            return mov
        except Exception:
            self.conn.rollback()
            raise


class Neo4jBom:
    """Publica la BOM en Neo4j y responde 'dónde se usa' con Cypher (consulta de verificación del DFS)."""

    def __init__(self, uri: str, user: str, password: str):
        from neo4j import GraphDatabase
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.driver.verify_connectivity()

    def close(self):
        self.driver.close()

    def load(self, items: dict[str, dict], edges: list[tuple[str, str, float]]) -> dict:
        with self.driver.session() as s:
            s.run("CREATE CONSTRAINT guardian_item_185348 IF NOT EXISTS FOR (n:Item) REQUIRE n.sku IS UNIQUE").consume()
            s.run("""UNWIND $rows AS r MERGE (i:Item {sku: r.sku})
                     SET i.name = r.name, i.status = r.status, i.procurement = r.procurement,
                         i.stock = r.stock, i.reorder_point = r.rop, i.early_warning = r.ewt""",
                  rows=[{"sku": k, "name": v["name"], "status": v["status"], "procurement": v["procurement"],
                         "stock": float(v["stock"]), "rop": float(v["reorder_point"]),
                         "ewt": float(v["early_warning"])} for k, v in items.items()]).consume()
            s.run("MATCH ()-[r:HAS_COMPONENT]->() DELETE r").consume()
            s.run("""UNWIND $rows AS r MATCH (p:Item {sku: r.p}), (c:Item {sku: r.c})
                     MERGE (p)-[x:HAS_COMPONENT]->(c) SET x.qty = r.q""",
                  rows=[{"p": p, "c": c, "q": q} for p, c, q in edges]).consume()
        return {"items": len(items), "bom_edges": len(edges)}

    def where_used(self, sku: str) -> list[str]:
        with self.driver.session() as s:
            return sorted(r["sku"] for r in s.run(
                "MATCH (a:Item)-[:HAS_COMPONENT*1..]->(:Item {sku: $sku}) RETURN DISTINCT a.sku AS sku", sku=sku))


def make_neo4j() -> Neo4jBom | None:
    uri = os.getenv("NEO4J_URI")
    if not uri:
        return None
    return Neo4jBom(uri, os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "password"))


class AuditLog:
    def __init__(self, path: Path | None = None):
        self.collection = None
        self.path = path or EVIDENCE_DIR / "decisiones_185348.jsonl"
        uri = os.getenv("MONGO_URI")
        if uri:
            from pymongo import MongoClient
            client = MongoClient(uri, serverSelectionTimeoutMS=5000)
            client.admin.command("ping")
            self.collection = client[os.getenv("MONGO_DB", "erp_simulator")][COLLECTION]
            self.target = f"MongoDB {COLLECTION}"
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.target = str(self.path.relative_to(EVIDENCE_DIR.parent))
            except ValueError:
                self.target = str(self.path)

    def record(self, event: str, sku: str | None, decision: str, detail: dict) -> dict:
        doc = {"agent": AGENT_ID, "event": event, "sku": sku, "decision": decision,
               "detail": json.loads(json.dumps(detail, default=json_default)),
               "timestamp": datetime.now(timezone.utc).isoformat()}
        if self.collection is not None:
            self.collection.insert_one(dict(doc))
        else:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
        return doc
