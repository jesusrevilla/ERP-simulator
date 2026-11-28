import os
from decimal import Decimal, ROUND_HALF_UP
from dotenv import load_dotenv
from neo4j import GraphDatabase

# Cargar variables de entorno (.env en la raíz del proyecto o carpeta actual)
load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USERNAME") or os.getenv("NEO4J_USER") or "neo4j"
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

TOLERANCIA_PRECIO_PCT = Decimal("0.02")  # 2% de tolerancia permitida (PU-04)


class FinControlAgent:
    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def inicializar_grafo_prueba(self):
        """Crea el escenario de prueba en Neo4j de forma idempotente (MERGE)."""
        query = """
        MERGE (p1:Proveedor {rfc: "PRO010101AAA", nombre: "Aceros del Centro SA", estatus: "A"})
        MERGE (p2:Proveedor {rfc: "PRO020202BBB", nombre: "Logistica Industrial MX", estatus: "I"})

        MERGE (oc1:OrdenCompra {id_oc: "OC-1001", cantidad_pedida: 100, precio_unitario: 50.00, moneda: "MXN"})
        MERGE (rec1:Recepcion {id_rec: "REC-1001", cantidad_recibida: 100})
        MERGE (p1)-[:TIENE_OC]->(oc1)
        MERGE (oc1)-[:TIENE_RECEPCION]->(rec1)

        MERGE (oc2:OrdenCompra {id_oc: "OC-1002", cantidad_pedida: 50, precio_unitario: 200.00, moneda: "MXN"})
        MERGE (rec2:Recepcion {id_rec: "REC-1002", cantidad_recibida: 45})
        MERGE (p1)-[:TIENE_OC]->(oc2)
        MERGE (oc2)-[:TIENE_RECEPCION]->(rec2)

        MERGE (fap1:FacturaAP {folio: "FAP-501", cantidad_facturada: 100, precio_unitario: 50.50, subtotal: 5050.00, iva: 808.00, total: 5858.00, estatus: "P"})
        MERGE (fap1)-[:EMITIDA_POR]->(p1)
        MERGE (fap1)-[:CORRESPONDE_A]->(oc1)

        MERGE (fap2:FacturaAP {folio: "FAP-502", cantidad_facturada: 50, precio_unitario: 230.00, subtotal: 11500.00, iva: 1840.00, total: 13340.00, estatus: "P"})
        MERGE (fap2)-[:EMITIDA_POR]->(p1)
        MERGE (fap2)-[:CORRESPONDE_A]->(oc2)

        MERGE (fap3:FacturaAP {folio: "FAP-503", cantidad_facturada: 10, precio_unitario: 100.00, subtotal: 1000.00, iva: 160.00, total: 1160.00, estatus: "P"})
        MERGE (fap3)-[:EMITIDA_POR]->(p2)
        MERGE (fap3)-[:CORRESPONDE_A]->(oc1)

        MERGE (c1:Cliente {id_cliente: "CLI-01", nombre: "Manufacturas Potosi", limite_credito: 50000.00, condiciones_pago: 30})
        MERGE (c2:Cliente {id_cliente: "CLI-02", nombre: "Autopartes Bajio", limite_credito: 20000.00, condiciones_pago: 15})

        MERGE (far1:FacturaAR {folio: "FAR-901", saldo_pendiente: 35000.00, dias_vencido: 45, estatus: "A"})
        MERGE (far2:FacturaAR {folio: "FAR-902", saldo_pendiente: 22000.00, dias_vencido: 10, estatus: "A"})
        MERGE (far3:FacturaAR {folio: "FAR-903", saldo_pendiente: 12000.00, dias_vencido: 0, estatus: "A"})

        MERGE (c1)-[:DEBE]->(far1)
        MERGE (c1)-[:DEBE]->(far2)
        MERGE (c2)-[:DEBE]->(far3)
        """
        with self.driver.session() as session:
            session.run(query)

    def auditar_ap_three_way_match(self):
        """Frente A/P: Valida proveedor activo, consistencia aritmetica y 3-Way Match."""
        print("\n============================================================")
        print("FRENTE A/P: AUDITORIA 3-WAY MATCH Y CONTROL DE TOLERANCIAS")
        print("============================================================")

        query = """
        MATCH (f:FacturaAP)-[:EMITIDA_POR]->(p:Proveedor),
              (f)-[:CORRESPONDE_A]->(oc:OrdenCompra)-[:TIENE_RECEPCION]->(r:Recepcion)
        RETURN f.folio AS folio, p.rfc AS rfc, p.nombre AS proveedor, p.estatus AS estatus_prov,
               oc.id_oc AS id_oc, oc.precio_unitario AS precio_oc,
               r.cantidad_recibida AS cant_recibida,
               f.cantidad_facturada AS cant_facturada, f.precio_unitario AS precio_fact,
               f.subtotal AS subtotal, f.iva AS iva, f.total AS total
        ORDER BY f.folio
        """
        with self.driver.session() as session:
            resultados = session.run(query).data()

        for row in resultados:
            folio = row["folio"]
            subtotal = Decimal(str(row["subtotal"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            iva = Decimal(str(row["iva"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total = Decimal(str(row["total"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            precio_oc = Decimal(str(row["precio_oc"]))
            precio_fact = Decimal(str(row["precio_fact"]))

            print(f"\n[Factura {folio}] Proveedor: {row['proveedor']} ({row['rfc']}) | OC: {row['id_oc']}")

            # Regla 1: Proveedor activo
            if row["estatus_prov"] != "A":
                print("  -> DECISION: RECHAZADA | Motivo: Proveedor inactivo en catalogo.")
                continue

            # Regla 2: Validacion CHECK aritmetica (Total = Subtotal + IVA)
            if (subtotal + iva) != total:
                print(f"  -> DECISION: BLOQUEADA | Motivo: Error aritmetico (Subtotal+IVA != Total).")
                continue

            # Regla 3: RN-04 Cantidad facturada no puede superar cantidad recibida
            if row["cant_facturada"] > row["cant_recibida"]:
                print(
                    f"  -> DECISION: BLOQUEADA (EN REVISION) | Motivo: Viola RN-04. "
                    f"Facturado ({row['cant_facturada']}) > Recibido ({row['cant_recibida']})."
                )
                continue

            # Regla 4: Variacion de precio vs tolerancia (PU-04 / PU-05)
            variacion_pct = abs(precio_fact - precio_oc) / precio_oc
            if variacion_pct == Decimal("0"):
                print("  -> DECISION: APROBADA | Motivo: 3-Way Match exacto.")
            elif variacion_pct <= TOLERANCIA_PRECIO_PCT:
                print(
                    f"  -> DECISION: APROBADA CON AJUSTE (PU-04) | "
                    f"Variacion de precio: {variacion_pct * 100:.2f}% (dentro de tolerancia 2.00%)."
                )
            else:
                print(
                    f"  -> DECISION: BLOQUEADA Y ESCALADA A COMPRAS (PU-05) | "
                    f"Variacion de precio: {variacion_pct * 100:.2f}% excede tolerancia."
                )

    def auditar_ar_credito_y_cobranza(self):
        """Frente A/R: Evalua limites de credito, morosidad y plan de cobranza."""
        print("\n============================================================")
        print("FRENTE A/R: EVALUACION DE CREDITO Y PLANEACION DE COBRANZA")
        print("============================================================")

        query_credito = """
        MATCH (c:Cliente)-[:DEBE]->(f:FacturaAR)
        WHERE f.estatus = "A"
        RETURN c.id_cliente AS id_cliente, c.nombre AS cliente, c.limite_credito AS limite,
               sum(f.saldo_pendiente) AS saldo_total,
               sum(CASE WHEN f.dias_vencido > 0 THEN f.saldo_pendiente ELSE 0 END) AS saldo_vencido
        ORDER BY c.id_cliente
        """
        query_plan = """
        MATCH (c:Cliente)-[:DEBE]->(f:FacturaAR)
        WHERE f.estatus = "A" AND f.saldo_pendiente > 0
        RETURN c.nombre AS cliente, f.folio AS folio, f.saldo_pendiente AS saldo, f.dias_vencido AS dias_vencido
        ORDER BY f.dias_vencido DESC, f.saldo_pendiente DESC
        """

        with self.driver.session() as session:
            clientes = session.run(query_credito).data()
            plan = session.run(query_plan).data()

        for c in clientes:
            limite = Decimal(str(c["limite"]))
            saldo = Decimal(str(c["saldo_total"]))
            vencido = Decimal(str(c["saldo_vencido"]))
            print(f"\n[Cliente {c['id_cliente']}] {c['cliente']}")
            print(f"  Limite: ${limite:,.2f} | Saldo Total: ${saldo:,.2f} | Saldo Vencido: ${vencido:,.2f}")

            if saldo > limite:
                print("  -> ALERTA CRITICA (RN-05): Credito excedido. Bloquear nuevos pedidos y escalar.")
            elif vencido > Decimal("0"):
                print("  -> ALERTA MEDIA: Cuenta con saldo vencido. Activar recordatorio de cobranza.")
            else:
                print("  -> ESTATUS OK: Cliente al corriente dentro de su limite de credito.")

        print("\n--- Plan de Priorizacion de Cobranza / Aplicacion de Pagos (RN-07) ---")
        for idx, item in enumerate(plan, start=1):
            saldo = Decimal(str(item["saldo"]))
            estado = f"VENCIDA ({item['dias_vencido']} dias)" if item["dias_vencido"] > 0 else "VIGENTE"
            print(f"  {idx}. {item['folio']} | {item['cliente']} | Saldo: ${saldo:,.2f} | {estado}")


if __name__ == "__main__":
    if not NEO4J_URI or not NEO4J_PASSWORD:
        raise EnvironmentError(
            "Faltan NEO4J_URI o NEO4J_PASSWORD en tu archivo .env."
        )

    agente = FinControlAgent(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    try:
        print("Iniciando Agente FinControl AI (Modulo AR&AP - Matricula 183618)...")
        agente.inicializar_grafo_prueba()
        agente.auditar_ap_three_way_match()
        agente.auditar_ar_credito_y_cobranza()
        print("\nAuditoria finalizada correctamente.")
    finally:
        agente.close()