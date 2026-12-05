// =====================================================================
// Consultas MongoDB sobre la bitácora del ItemMaster Guardian (185348)
// Uso: mongosh "mongodb://localhost:27017/erp_simulator" mongo/consultas_mongo_185348.js
// =====================================================================
const col = db.getCollection("item_guardian_decisions_185348");

print("1. Decisiones por evento");
printjson(col.aggregate([
  { $group: { _id: { evento: "$event", decision: "$decision" }, total: { $sum: 1 } } },
  { $sort: { "_id.evento": 1, "_id.decision": 1 } }
]).toArray());

print("2. Movimientos rechazados y su motivo (Fin Rechazado)");
printjson(col.find(
  { event: "InventoryMovementValidated", decision: "RECHAZADO" },
  { _id: 0, sku: 1, "detail.tipo": 1, "detail.motivos": 1, "detail.regla_bpmn": 1 }
).toArray());

print("3. Cambios de ciclo de vida con dependencias encontradas por DFS");
printjson(col.find(
  { event: { $in: ["ItemLifecycleChangeRequested", "ItemObsoletedEvent", "ItemActivatedEvent"] } },
  { _id: 0, sku: 1, decision: 1, "detail.estado_nuevo": 1, "detail.dependencias_dfs.sku": 1, "detail.escalamiento": 1 }
).toArray());

print("4. Ajustes de punto de reorden (Hill Climbing)");
printjson(col.find(
  { event: "ReorderPointOptimized" },
  { _id: 0, sku: 1, "detail.rop_anterior": 1, "detail.rop_nuevo": 1, "detail.costo_anterior": 1,
    "detail.costo_nuevo": 1, "detail.iteraciones": 1 }
).toArray());

print("5. Alertas del último monitoreo");
printjson(col.find({ event: "StockMonitorRun" },
  { _id: 0, "detail.alertas.sku": 1, "detail.alertas.tipo": 1, "detail.alertas.severidad": 1 })
  .sort({ timestamp: -1 }).limit(1).toArray());
