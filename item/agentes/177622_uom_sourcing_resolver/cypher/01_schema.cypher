// =====================================================================
// Agente 5 - UoM & Sourcing Parameter Resolver | 177622
// 01. Esquema del Knowledge Graph (restricciones e indices)
// =====================================================================
// Modelo:
//   (:Unit {code, name, dimension})
//   (:Unit)-[:CONVERTS_TO {factor, factorNum, exact, scope, authorized}]->(:Unit)
//        scope = 'GLOBAL' (aplica a todos) o ItemCode (equivalencia propia del articulo)
//   (:Item {code, name, itemType, category, critical, onHand, reorderPoint,
//           maxStock, maxLeadTimeDays})-[:INVENTORY_UOM]->(:Unit)
//   (:Vendor {code, name, status, capacityOrders})
//   (:Item)-[:SUPPLIED_BY {preferred, leadTimeDays, purchaseUom, moq,
//                          orderMultiple, unitCost}]->(:Vendor)     // Item_Vendor_Params
//   (:ConversionRequest {id, qty, fromUom, toUom})-[:FOR_ITEM]->(:Item)
//   (:AgentDecision {runId, type, severity, message})-[:ABOUT_ITEM|WITH_VENDOR]->(...)
//   (:PurchaseRecommendation {runId, orderQty, ...})-[:FOR_ITEM|FROM_VENDOR]->(...)
// =====================================================================

CREATE CONSTRAINT unit_code IF NOT EXISTS FOR (u:Unit) REQUIRE u.code IS UNIQUE;
CREATE CONSTRAINT item_code IF NOT EXISTS FOR (i:Item) REQUIRE i.code IS UNIQUE;
CREATE CONSTRAINT vendor_code IF NOT EXISTS FOR (v:Vendor) REQUIRE v.code IS UNIQUE;
CREATE CONSTRAINT convreq_id IF NOT EXISTS FOR (r:ConversionRequest) REQUIRE r.id IS UNIQUE;
CREATE INDEX decision_run IF NOT EXISTS FOR (d:AgentDecision) ON (d.runId);
