// =========================================================================
// 1. POBLADO DEL GRAFO DE CONOCIMIENTO AR&AP (FinControl AI - 183618)
// =========================================================================

// Proveedores (A/P)
MERGE (p1:Proveedor {rfc: "PRO010101AAA", nombre: "Aceros del Centro SA", estatus: "A"})
MERGE (p2:Proveedor {rfc: "PRO020202BBB", nombre: "Logistica Industrial MX", estatus: "I"})

// Órdenes de Compra (OC) y Recepciones
MERGE (oc1:OrdenCompra {id_oc: "OC-1001", cantidad_pedida: 100, precio_unitario: 50.00, moneda: "MXN"})
MERGE (rec1:Recepcion {id_rec: "REC-1001", cantidad_recibida: 100})
MERGE (p1)-[:TIENE_OC]->(oc1)
MERGE (oc1)-[:TIENE_RECEPCION]->(rec1)

MERGE (oc2:OrdenCompra {id_oc: "OC-1002", cantidad_pedida: 50, precio_unitario: 200.00, moneda: "MXN"})
MERGE (rec2:Recepcion {id_rec: "REC-1002", cantidad_recibida: 45})
MERGE (p1)-[:TIENE_OC]->(oc2)
MERGE (oc2)-[:TIENE_RECEPCION]->(rec2)

// Facturas de Proveedor (A/P)
// Caso 1: Match con variación mínima de precio (dentro de tolerancia 2%)
MERGE (fap1:FacturaAP {folio: "FAP-501", cantidad_facturada: 100, precio_unitario: 50.50, subtotal: 5050.00, iva: 808.00, total: 5858.00, estatus: "P"})
MERGE (fap1)-[:EMITIDA_POR]->(p1)
MERGE (fap1)-[:CORRESPONDE_A]->(oc1)

// Caso 2: Cantidad facturada mayor a recibida (viola RN-04) y precio fuera de tolerancia
MERGE (fap2:FacturaAP {folio: "FAP-502", cantidad_facturada: 50, precio_unitario: 230.00, subtotal: 11500.00, iva: 1840.00, total: 13340.00, estatus: "P"})
MERGE (fap2)-[:EMITIDA_POR]->(p1)
MERGE (fap2)-[:CORRESPONDE_A]->(oc2)

// Caso 3: Proveedor inactivo
MERGE (fap3:FacturaAP {folio: "FAP-503", cantidad_facturada: 10, precio_unitario: 100.00, subtotal: 1000.00, iva: 160.00, total: 1160.00, estatus: "P"})
MERGE (fap3)-[:EMITIDA_POR]->(p2)
MERGE (fap3)-[:CORRESPONDE_A]->(oc1)

// Clientes y Facturas por Cobrar (A/R)
MERGE (c1:Cliente {id_cliente: "CLI-01", nombre: "Manufacturas Potosi", limite_credito: 50000.00, condiciones_pago: 30})
MERGE (c2:Cliente {id_cliente: "CLI-02", nombre: "Autopartes Bajio", limite_credito: 20000.00, condiciones_pago: 15})

MERGE (far1:FacturaAR {folio: "FAR-901", saldo_pendiente: 35000.00, dias_vencido: 45, estatus: "A"})
MERGE (far2:FacturaAR {folio: "FAR-902", saldo_pendiente: 22000.00, dias_vencido: 10, estatus: "A"})
MERGE (far3:FacturaAR {folio: "FAR-903", saldo_pendiente: 12000.00, dias_vencido: 0, estatus: "A"})

MERGE (c1)-[:DEBE]->(far1)
MERGE (c1)-[:DEBE]->(far2)
MERGE (c2)-[:DEBE]->(far3)

// =========================================================================
// 2. CONSULTAS DE AUDITORÍA DEL AGENTE
// =========================================================================

// Q1: Extracción para 3-Way Match (A/P)
MATCH (f:FacturaAP)-[:EMITIDA_POR]->(p:Proveedor),
      (f)-[:CORRESPONDE_A]->(oc:OrdenCompra)-[:TIENE_RECEPCION]->(r:Recepcion)
RETURN f.folio AS folio, p.rfc AS rfc, p.estatus AS estatus_proveedor,
       oc.id_oc AS id_oc, oc.precio_unitario AS precio_oc,
       r.cantidad_recibida AS cant_recibida,
       f.cantidad_facturada AS cant_facturada, f.precio_unitario AS precio_facturado,
       f.subtotal AS subtotal, f.iva AS iva, f.total AS total;

// Q2: Evaluación de Límite de Crédito y Saldo Vencido (A/R)
MATCH (c:Cliente)-[:DEBE]->(f:FacturaAR)
WHERE f.estatus = "A"
RETURN c.id_cliente AS id_cliente, c.nombre AS cliente, c.limite_credito AS limite_credito,
       sum(f.saldo_pendiente) AS saldo_total,
       sum(CASE WHEN f.dias_vencido > 0 THEN f.saldo_pendiente ELSE 0 END) AS saldo_vencido;

// Q3: Priorización de Cobranza / Aplicación Óptima de Pagos (A/R)
MATCH (c:Cliente)-[:DEBE]->(f:FacturaAR)
WHERE f.estatus = "A" AND f.saldo_pendiente > 0
RETURN c.nombre AS cliente, f.folio AS folio, f.saldo_pendiente AS saldo, f.dias_vencido AS dias_vencido
ORDER BY f.dias_vencido DESC, f.saldo_pendiente DESC;