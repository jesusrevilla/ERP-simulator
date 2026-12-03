"""Fuentes de datos del agente.

- JsonRepository: lee el archivo semilla (modo local / pruebas unitarias).
- Neo4jRepository: lee y escribe el Knowledge Graph en Neo4j mediante Cypher.
"""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any, Iterable

from .models import (
    Conversion,
    ConversionRequest,
    Dataset,
    Item,
    ItemVendorParams,
    Unit,
    Vendor,
)


# ---------------------------------------------------------------------------
# Construccion del Dataset a partir de diccionarios (comun a JSON y Neo4j)
# ---------------------------------------------------------------------------

def _frac(value: Any) -> Fraction:
    return Fraction(str(value))


def dataset_from_dict(raw: dict) -> Dataset:
    ds = Dataset()
    for u in raw.get("units", []):
        ds.units[u["code"]] = Unit(u["code"], u["name"], u["dimension"])
    for c in raw.get("conversions", []):
        ds.conversions.append(
            Conversion(
                from_uom=c["from"],
                to_uom=c["to"],
                factor=_frac(c["factor"]),
                exact=bool(c.get("exact", True)),
                scope=c.get("scope", "GLOBAL"),
                authorized=bool(c.get("authorized", True)),
                note=c.get("nota", "") or "",
            )
        )
    for i in raw.get("items", []):
        ds.items[i["code"]] = Item(
            code=i["code"],
            name=i["name"],
            item_type=i.get("itemType", ""),
            category=i.get("category", ""),
            critical=bool(i.get("critical", False)),
            inventory_uom=i["inventoryUom"],
            on_hand=_frac(i["onHand"]),
            reorder_point=_frac(i["reorderPoint"]),
            max_stock=_frac(i["maxStock"]),
            max_lead_time_days=i.get("maxLeadTimeDays"),
        )
    for v in raw.get("vendors", []):
        ds.vendors[v["code"]] = Vendor(
            v["code"], v["name"], v["status"], int(v.get("capacityOrders", 99))
        )
    for p in raw.get("itemVendorParams", []):
        ds.item_vendor_params.append(
            ItemVendorParams(
                item=p["item"],
                vendor=p["vendor"],
                preferred=bool(p.get("preferred", False)),
                lead_time_days=int(p["leadTimeDays"]),
                purchase_uom=p["purchaseUom"],
                moq=int(p.get("moq", 1)),
                order_multiple=int(p.get("orderMultiple", 1)),
                unit_cost=_frac(p.get("unitCost", 0)),
            )
        )
    for r in raw.get("conversionRequests", []):
        ds.conversion_requests.append(
            ConversionRequest(
                id=r["id"],
                item=r["item"],
                qty=_frac(r["qty"]),
                from_uom=r["from"],
                to_uom=r["to"],
                context=r.get("contexto", "") or "",
            )
        )
    return ds


class JsonRepository:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def raw(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def load(self) -> Dataset:
        return dataset_from_dict(self.raw())


# ---------------------------------------------------------------------------
# Neo4j
# ---------------------------------------------------------------------------

SCHEMA_STATEMENTS = [
    "CREATE CONSTRAINT unit_code IF NOT EXISTS FOR (u:Unit) REQUIRE u.code IS UNIQUE",
    "CREATE CONSTRAINT item_code IF NOT EXISTS FOR (i:Item) REQUIRE i.code IS UNIQUE",
    "CREATE CONSTRAINT vendor_code IF NOT EXISTS FOR (v:Vendor) REQUIRE v.code IS UNIQUE",
    "CREATE CONSTRAINT convreq_id IF NOT EXISTS FOR (r:ConversionRequest) REQUIRE r.id IS UNIQUE",
    "CREATE INDEX decision_run IF NOT EXISTS FOR (d:AgentDecision) ON (d.runId)",
]

SEED_STATEMENTS = {
    "units": """
        UNWIND $rows AS row
        MERGE (u:Unit {code: row.code})
        SET u.name = row.name, u.dimension = row.dimension
    """,
    "conversions": """
        UNWIND $rows AS row
        MATCH (a:Unit {code: row.from}), (b:Unit {code: row.to})
        MERGE (a)-[c:CONVERTS_TO {scope: row.scope}]->(b)
        SET c.factor = toString(row.factor),
            c.factorNum = toFloat(row.factor),
            c.exact = coalesce(row.exact, true),
            c.authorized = coalesce(row.authorized, true),
            c.nota = coalesce(row.nota, '')
    """,
    "items": """
        UNWIND $rows AS row
        MERGE (i:Item {code: row.code})
        SET i.name = row.name, i.itemType = row.itemType, i.category = row.category,
            i.critical = row.critical, i.onHand = row.onHand,
            i.reorderPoint = row.reorderPoint, i.maxStock = row.maxStock,
            i.maxLeadTimeDays = row.maxLeadTimeDays
        WITH i, row
        MATCH (u:Unit {code: row.inventoryUom})
        OPTIONAL MATCH (i)-[old:INVENTORY_UOM]->()
        DELETE old
        MERGE (i)-[:INVENTORY_UOM]->(u)
    """,
    "vendors": """
        UNWIND $rows AS row
        MERGE (v:Vendor {code: row.code})
        SET v.name = row.name, v.status = row.status, v.capacityOrders = row.capacityOrders
    """,
    "itemVendorParams": """
        UNWIND $rows AS row
        MATCH (i:Item {code: row.item}), (v:Vendor {code: row.vendor})
        MERGE (i)-[s:SUPPLIED_BY]->(v)
        SET s.preferred = row.preferred, s.leadTimeDays = row.leadTimeDays,
            s.purchaseUom = row.purchaseUom, s.moq = row.moq,
            s.orderMultiple = row.orderMultiple, s.unitCost = row.unitCost
    """,
    "conversionRequests": """
        UNWIND $rows AS row
        MATCH (i:Item {code: row.item})
        MERGE (r:ConversionRequest {id: row.id})
        SET r.qty = toString(row.qty), r.fromUom = row.from, r.toUom = row.to,
            r.contexto = row.contexto
        MERGE (r)-[:FOR_ITEM]->(i)
    """,
}

READ_QUERIES = {
    "units": "MATCH (u:Unit) RETURN u.code AS code, u.name AS name, u.dimension AS dimension ORDER BY code",
    "conversions": """
        MATCH (a:Unit)-[c:CONVERTS_TO]->(b:Unit)
        RETURN a.code AS from, b.code AS to, c.factor AS factor, c.exact AS exact,
               c.scope AS scope, c.authorized AS authorized, c.nota AS nota
        ORDER BY scope, from, to
    """,
    "items": """
        MATCH (i:Item)-[:INVENTORY_UOM]->(u:Unit)
        RETURN i.code AS code, i.name AS name, i.itemType AS itemType, i.category AS category,
               i.critical AS critical, u.code AS inventoryUom, i.onHand AS onHand,
               i.reorderPoint AS reorderPoint, i.maxStock AS maxStock,
               i.maxLeadTimeDays AS maxLeadTimeDays
        ORDER BY code
    """,
    "vendors": """
        MATCH (v:Vendor)
        RETURN v.code AS code, v.name AS name, v.status AS status, v.capacityOrders AS capacityOrders
        ORDER BY code
    """,
    "itemVendorParams": """
        MATCH (i:Item)-[s:SUPPLIED_BY]->(v:Vendor)
        RETURN i.code AS item, v.code AS vendor, s.preferred AS preferred,
               s.leadTimeDays AS leadTimeDays, s.purchaseUom AS purchaseUom, s.moq AS moq,
               s.orderMultiple AS orderMultiple, s.unitCost AS unitCost
        ORDER BY item, vendor
    """,
    "conversionRequests": """
        MATCH (r:ConversionRequest)-[:FOR_ITEM]->(i:Item)
        RETURN r.id AS id, i.code AS item, r.qty AS qty, r.fromUom AS from,
               r.toUom AS to, r.contexto AS contexto
        ORDER BY id
    """,
}

WRITE_DECISIONS = """
    UNWIND $rows AS row
    CREATE (d:AgentDecision {
        runId: $runId, agent: 'UoM & Sourcing Parameter Resolver', type: row.type,
        severity: row.severity, message: row.message, createdAt: datetime()
    })
    WITH d, row
    OPTIONAL MATCH (i:Item {code: row.item})
    FOREACH (_ IN CASE WHEN i IS NULL THEN [] ELSE [1] END | MERGE (d)-[:ABOUT_ITEM]->(i))
    WITH d, row
    OPTIONAL MATCH (v:Vendor {code: row.vendor})
    FOREACH (_ IN CASE WHEN v IS NULL THEN [] ELSE [1] END | MERGE (d)-[:WITH_VENDOR]->(v))
"""

WRITE_RECOMMENDATIONS = """
    UNWIND $rows AS row
    MATCH (i:Item {code: row.item}), (v:Vendor {code: row.vendor})
    CREATE (r:PurchaseRecommendation {
        runId: $runId, orderQty: row.orderQty, purchaseUom: row.purchaseUom,
        receivedInventoryQty: row.receivedQty, overbuyPct: row.overbuyPct,
        heuristic: row.heuristic, status: row.status, createdAt: datetime()
    })
    MERGE (r)-[:FOR_ITEM]->(i)
    MERGE (r)-[:FROM_VENDOR]->(v)
"""


class Neo4jRepository:
    """Lee/escribe el grafo de conocimiento en Neo4j."""

    def __init__(self, uri: str, user: str, password: str, database: str | None = None):
        from neo4j import GraphDatabase  # import diferido: no requerido en modo JSON

        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database

    def close(self) -> None:
        self.driver.close()

    def _run(self, query: str, **params) -> list[dict]:
        records, _, _ = self.driver.execute_query(query, params, database_=self.database)
        return [r.data() for r in records]

    def apply_schema(self) -> None:
        for stmt in SCHEMA_STATEMENTS:
            self._run(stmt)

    def reset(self) -> None:
        self._run("MATCH (n) DETACH DELETE n")

    def seed(self, raw: dict) -> dict[str, int]:
        """Carga el archivo semilla en el grafo (idempotente con MERGE)."""
        self.apply_schema()
        counts = {}
        for key, stmt in SEED_STATEMENTS.items():
            rows = raw.get(key, [])
            self._run(stmt, rows=rows)
            counts[key] = len(rows)
        return counts

    def load(self) -> Dataset:
        raw = {key: self._run(q) for key, q in READ_QUERIES.items()}
        return dataset_from_dict(raw)

    def write_results(self, run_id: str, actions: Iterable[dict], recommendations: Iterable[dict]) -> None:
        self._run(WRITE_DECISIONS, runId=run_id, rows=list(actions))
        self._run(WRITE_RECOMMENDATIONS, runId=run_id, rows=list(recommendations))

    def query(self, cypher: str, **params) -> list[dict]:
        return self._run(cypher, **params)
