import json
import os
from datetime import datetime, timezone
from neo4j import GraphDatabase


NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")
UMBRAL_AUTORIZACION = 50000.00


class GraphAuditARAPAgent:
    """Agente Inteligente de Auditoria Contable y Compensacion Cruzada AR/AP (185548)."""

    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def inicializar_grafo_prueba(self):
        """Carga un escenario controlado de transacciones AR/AP en Neo4j."""
        with self.driver.session() as session:
            # Limpieza idempotente solo de nodos de este agente
            session.run("MATCH (n:GraphAudit185548) DETACH DELETE n")

            query_seed = """
            // 1. Socio dual (Cliente y Proveedor) para escenario de Netting AR/AP
            CREATE (s1:SocioNegocio:GraphAudit185548 {
                rfc: 'APO9805121A1', nombre: 'Aceros Potosinos S.A.', estatus: 'A'
            })
            CREATE (far1:FacturaAR:GraphAudit185548 {
                folio: 'FAR-1001', fecha: '2026-11-10', subtotal: 38793.10,
                iva: 6206.90, total: 45000.00, saldo: 45000.00, estatus: 'A'
            })
            CREATE (fap1:FacturaAP:GraphAudit185548 {
                folio: 'FAP-2001', fecha: '2026-11-12', subtotal: 27586.21,
                iva: 4413.79, total: 32000.00, saldo: 32000.00, estatus: 'A'
            })
            CREATE (s1)-[:TIENE_CXC]->(far1)
            CREATE (s1)-[:TIENE_CXP]->(fap1)

            // 2. Escenario de sobre-aplicacion de Pago + Nota de Credito
            CREATE (s2:SocioNegocio:GraphAudit185548 {
                rfc: 'MCO0410109B2', nombre: 'Manufacturas del Centro S.A.', estatus: 'A'
            })
            CREATE (far2:FacturaAR:GraphAudit185548 {
                folio: 'FAR-1002', fecha: '2026-11-15', subtotal: 10000.00,
                iva: 1600.00, total: 11600.00, saldo: 11600.00, estatus: 'A'
            })
            CREATE (p1:Pago:GraphAudit185548 {folio: 'PAG-501', monto: 8000.00})
            CREATE (nc1:NotaCredito:GraphAudit185548 {folio: 'NCR-301', monto: 5000.00})
            CREATE (s2)-[:TIENE_CXC]->(far2)
            CREATE (p1)-[:CUBRE]->(far2)
            CREATE (nc1)-[:AJUSTA]->(far2)

            // 3. Escenario de fraccionamiento de facturas para evadir umbral ($50,000)
            CREATE (s3:SocioNegocio:GraphAudit185548 {
                rfc: 'SIC1203047C3', nombre: 'Suministros Industriales del Centro', estatus: 'A'
            })
            CREATE (fap2:FacturaAP:GraphAudit185548 {
                folio: 'FAP-2010', fecha: '2026-11-30', subtotal: 41810.34,
                iva: 6689.66, total: 48500.00, saldo: 48500.00, estatus: 'A'
            })
            CREATE (fap3:FacturaAP:GraphAudit185548 {
                folio: 'FAP-2011', fecha: '2026-11-30', subtotal: 42241.38,
                iva: 6758.62, total: 49000.00, saldo: 49000.00, estatus: 'A'
            })
            CREATE (fap4:FacturaAP:GraphAudit185548 {
                folio: 'FAP-2012', fecha: '2026-11-30', subtotal: 41206.90,
                iva: 6593.10, total: 47800.00, saldo: 47800.00, estatus: 'A'
            })
            CREATE (s3)-[:TIENE_CXP]->(fap2)
            CREATE (s3)-[:TIENE_CXP]->(fap3)
            CREATE (s3)-[:TIENE_CXP]->(fap4)

            // 4. Asiento contable huerfano sin documento origen
            CREATE (pol1:AsientoContable:GraphAudit185548 {
                poliza: 'POL-9004', cargo: 18500.00, abono: 18500.00, estatus: 'A'
            })
            """
            session.run(query_seed)

    def auditar_compensacion_cruzada(self):
        query = """
        MATCH (s:SocioNegocio:GraphAudit185548)-[:TIENE_CXC]->(ar:FacturaAR),
              (s)-[:TIENE_CXP]->(ap:FacturaAP)
        WHERE ar.estatus = 'A' AND ap.estatus = 'A' AND ar.saldo > 0 AND ap.saldo > 0
        RETURN s.rfc AS rfc,
               s.nombre AS socio,
               ar.folio AS factura_ar,
               ar.saldo AS saldo_ar,
               ap.folio AS factura_ap,
               ap.saldo AS saldo_ap,
               CASE WHEN ar.saldo < ap.saldo THEN ar.saldo ELSE ap.saldo END AS monto_compensable
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query)]

    def auditar_sobreaplicacion_documentos(self):
        query = """
        MATCH (f:FacturaAR:GraphAudit185548)
        OPTIONAL MATCH (p:Pago)-[:CUBRE]->(f)
        OPTIONAL MATCH (nc:NotaCredito)-[:AJUSTA]->(f)
        WITH f,
             coalesce(sum(DISTINCT p.monto), 0.0) AS total_pagos,
             coalesce(sum(DISTINCT nc.monto), 0.0) AS total_nc
        WHERE (total_pagos + total_nc) > f.total
        RETURN f.folio AS folio,
               f.total AS total_factura,
               total_pagos,
               total_nc,
               round((total_pagos + total_nc) - f.total, 2) AS excedente_detectado
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query)]

    def auditar_fraccionamiento_facturas(self):
        query = """
        MATCH (s:SocioNegocio:GraphAudit185548)-[:TIENE_CXP]->(ap:FacturaAP)
        WHERE ap.total < $umbral AND ap.estatus = 'A'
        WITH s, ap.fecha AS fecha, count(ap) AS cantidad_facturas,
             collect(ap.folio) AS folios, round(sum(ap.total), 2) AS monto_acumulado
        WHERE cantidad_facturas >= 2 AND monto_acumulado > $umbral
        RETURN s.rfc AS rfc,
               s.nombre AS proveedor,
               fecha,
               cantidad_facturas,
               folios,
               monto_acumulado
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query, umbral=UMBRAL_AUTORIZACION)]

    def auditar_polizas_huerfanas(self):
        query = """
        MATCH (pol:AsientoContable:GraphAudit185548)
        WHERE NOT ()-[:GENERA_ASIENTO]->(pol)
        RETURN pol.poliza AS poliza, pol.cargo AS cargo, pol.abono AS abono
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query)]

    def ejecutar_auditoria_completa(self):
        self.inicializar_grafo_prueba()
        reporte = {
            "agente": "GraphAudit AR/AP",
            "matricula": "185548",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "hallazgos": {
                "recomendaciones_netting_ar_ap": self.auditar_compensacion_cruzada(),
                "bloqueos_sobreaplicacion": self.auditar_sobreaplicacion_documentos(),
                "alertas_fraccionamiento": self.auditar_fraccionamiento_facturas(),
                "polizas_contables_huerfanas": self.auditar_polizas_huerfanas(),
            },
        }
        return reporte


if __name__ == "__main__":
    agent = GraphAuditARAPAgent(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    try:
        resultado = agent.ejecutar_auditoria_completa()
        output_path = os.path.join("AR&AP", "evidencia_graph_audit_185548.json")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(resultado, f, indent=2, ensure_ascii=False)

        print("=== EJECUCION EXITOSA: GraphAudit AR/AP (185548) ===")
        print(json.dumps(resultado, indent=2, ensure_ascii=False))
    finally:
        agent.close()