"""Consultas MongoDB sobre la bitácora del ItemMaster Guardian (185348).

Mismas consultas que consultas_mongo_185348.js, con pymongo (se usan en GitHub Actions).
Variables: MONGO_URI, MONGO_DB.
"""

import json
import os
import sys

from pymongo import MongoClient

col = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))[
    os.getenv("MONGO_DB", "erp_simulator")]["item_guardian_decisions_185348"]


def show(title, rows):
    print(f"\n{title}")
    print(json.dumps(list(rows), indent=2, ensure_ascii=False, default=str))


show("1. Decisiones por evento", col.aggregate([
    {"$group": {"_id": {"evento": "$event", "decision": "$decision"}, "total": {"$sum": 1}}},
    {"$sort": {"_id.evento": 1, "_id.decision": 1}}]))
show("2. Movimientos rechazados y su motivo (Fin Rechazado)", col.find(
    {"event": "InventoryMovementValidated", "decision": "RECHAZADO"},
    {"_id": 0, "sku": 1, "detail.tipo": 1, "detail.motivos": 1, "detail.regla_bpmn": 1}))
show("3. Cambios de ciclo de vida con dependencias encontradas por DFS", col.find(
    {"event": {"$in": ["ItemLifecycleChangeRequested", "ItemObsoletedEvent", "ItemActivatedEvent"]}},
    {"_id": 0, "sku": 1, "decision": 1, "detail.estado_nuevo": 1, "detail.dependencias_dfs.sku": 1,
     "detail.escalamiento": 1}))
show("4. Ajustes de punto de reorden (Hill Climbing)", col.find(
    {"event": "ReorderPointOptimized"},
    {"_id": 0, "sku": 1, "detail.rop_anterior": 1, "detail.rop_nuevo": 1, "detail.costo_anterior": 1,
     "detail.costo_nuevo": 1, "detail.iteraciones": 1}))
show("5. Alertas del último monitoreo", col.find(
    {"event": "StockMonitorRun"}, {"_id": 0, "detail.alertas.sku": 1, "detail.alertas.tipo": 1,
                                   "detail.alertas.severidad": 1}).sort("timestamp", -1).limit(1))

total = col.count_documents({})
print(f"\nDocumentos en la bitácora: {total}")
sys.exit(0 if total > 0 else 1)
