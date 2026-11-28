// =========================================================================
// TRAZABILIDAD DE EVENTOS ISA-95 Y PATRÓN SAGA EN NEO4J (Matrícula: 183618)
// =========================================================================

// 1. Poblar grafo de una Saga con fallo en paso 7 y compensación
MERGE (s:SagaPago {saga_id: "SAGA-2026-01", invoice_id: "INV-994812", batch_id: "PBATCH-20261110-88", estatus: "COMPENSATED"})
MERGE (e1:EventoISA95 {code: "EVT-ERP-PAY-001", nombre: "InvoiceApprovedForPaymentEvent", fase: "PREPARATION", idempotency_key: "IDEMP-INV-994812-01"})
MERGE (e4:EventoISA95 {code: "EVT-ERP-PAY-004", nombre: "AccountBalanceReservedEvent", fase: "LOCKED", aislamiento: "SERIALIZABLE"})
MERGE (e7:EventoISA95 {code: "EVT-ERP-PAY-007", nombre: "BankTransactionDispatchedEvent", fase: "EXTERNAL_DISPATCH", resultado: "TIMEOUT"})
MERGE (c1:Compensacion {code: "EVT-ERP-PAY-003-COMPENSATE", accion: "ReleaseAccountBalanceReservation"})

MERGE (s)-[:EJECUTA]->(e1)
MERGE (e1)-[:SIGUIENTE]->(e4)
MERGE (e4)-[:SIGUIENTE]->(e7)
MERGE (e7)-[:DISPARA_COMPENSACION]->(c1)
MERGE (c1)-[:REVIERTE]->(e4);

// 2. Poblar una Saga huérfana/incompleta (para prueba de auditoría)
MERGE (s2:SagaPago {saga_id: "SAGA-2026-02", invoice_id: "INV-994899", estatus: "LOCKING"});

// =========================================================================
// CONSULTAS CYPHER DE AUDITORÍA PARA AGENTES INTELIGENTES
// =========================================================================

// Q1: Trazabilidad completa de Sagas que requirieron compensación
MATCH (s:SagaPago)-[:EJECUTA]->(e1:EventoISA95)-[:SIGUIENTE*0..10]->(ef:EventoISA95)-[:DISPARA_COMPENSACION]->(c:Compensacion)
RETURN s.saga_id AS saga, s.invoice_id AS factura, ef.code AS evento_fallido, c.code AS compensacion_aplicada;

// Q2: Detección de Sagas huérfanas (sin eventos registrados)
MATCH (s:SagaPago)
WHERE NOT (s)-[:EJECUTA]->(:EventoISA95)
RETURN s.saga_id AS saga_huerfana, s.invoice_id AS factura, s.estatus AS estatus;