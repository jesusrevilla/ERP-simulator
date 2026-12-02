import json
import os
from datetime import datetime, timezone
from neo4j import GraphDatabase


NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")
VENTANA_DUPLICADOS_DIAS = 5
FECHA_CORTE = "2026-12-01"


class TreasuryShieldARAPAgent:
    """Agente Inteligente de Conciliacion Bancaria, Antifraude AP, Aging y Riesgo Grupal (184997)."""

    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def inicializar_grafo_prueba(self):
        """Carga escenarios controlados en Neo4j aislados con la etiqueta TreasuryShield184997."""
        with self.driver.session() as session:
            session.run("MATCH (n:TreasuryShield184997) DETACH DELETE n")

            query_seed = """
            // 1. Escenario de Conciliacion Bancaria (1 correcto, 1 sin respaldo ERP, 1 diferencia en monto)
            CREATE (m1:MovimientoBancario:TreasuryShield184997 {
                ref_spei: 'SPEI-20261125-001', fecha: date('2026-11-25'),
                tipo: 'ABONO', monto: 15000.00
            })
            CREATE (cob1:CobroAR:TreasuryShield184997 {
                folio: 'COB-1001', fecha: date('2026-11-25'), monto: 15000.00
            })
            CREATE (m1)-[:CONCILIADO_CON]->(cob1)

            CREATE (m2:MovimientoBancario:TreasuryShield184997 {
                ref_spei: 'SPEI-20261128-999', fecha: date('2026-11-28'),
                tipo: 'CARGO', monto: 22500.00
            })

            CREATE (m3:MovimientoBancario:TreasuryShield184997 {
                ref_spei: 'SPEI-20261129-404', fecha: date('2026-11-29'),
                tipo: 'ABONO', monto: 18900.00
            })
            CREATE (cob2:CobroAR:TreasuryShield184997 {
                folio: 'COB-1002', fecha: date('2026-11-29'), monto: 18000.00
            })
            CREATE (m3)-[:CONCILIADO_CON]->(cob2)

            // 2. Escenario Antifraude AP: Pago duplicado en ventana <= 5 dias y CLABE compartida
            CREATE (prov1:Proveedor:TreasuryShield184997 {
                rfc: 'LOG150218AA1', nombre: 'Logistica del Bajio S.A.'
            })
            CREATE (prov2:Proveedor:TreasuryShield184997 {
                rfc: 'TRA210903BB2', nombre: 'Transportes Express Potosi S.A.'
            })
            CREATE (cta1:CuentaBancaria:TreasuryShield184997 {
                clabe: '012320001948572610', banco: 'BBVA'
            })
            CREATE (prov1)-[:USA_CUENTA]->(cta1)
            CREATE (prov2)-[:USA_CUENTA]->(cta1)

            CREATE (pag1:PagoAP:TreasuryShield184997 {
                folio: 'PAG-AP-701', fecha: date('2026-11-24'), monto: 34800.00
            })
            CREATE (pag2:PagoAP:TreasuryShield184997 {
                folio: 'PAG-AP-704', fecha: date('2026-11-27'), monto: 34800.00
            })
            CREATE (prov1)-[:RECIBIO_PAGO]->(pag1)
            CREATE (prov1)-[:RECIBIO_PAGO]->(pag2)

            // 3 y 4. Escenario de Grupo Corporativo + Aging / Dunning / Reserva Incobrable
            CREATE (grp1:GrupoCorporativo:TreasuryShield184997 {
                codigo: 'GRP-IND-01', nombre: 'Grupo Industrial Altiplano',
                limite_credito_grupal: 100000.00
            })
            CREATE (cli1:Cliente:TreasuryShield184997 {
                rfc: 'MET110505CC1', nombre: 'Metalmecanica Altiplano S.A.'
            })
            CREATE (cli2:Cliente:TreasuryShield184997 {
                rfc: 'ENS180712DD2', nombre: 'Ensambles del Centro S.A.'
            })
            CREATE (cli1)-[:PERTENECE_A]->(grp1)
            CREATE (cli2)-[:PERTENECE_A]->(grp1)

            CREATE (far1:FacturaAR:TreasuryShield184997 {
                folio: 'FAR-301', fecha_vencimiento: date('2026-11-15'),
                saldo: 25000.00, estatus: 'A'
            })
            CREATE (far2:FacturaAR:TreasuryShield184997 {
                folio: 'FAR-302', fecha_vencimiento: date('2026-10-15'),
                saldo: 35000.00, estatus: 'A'
            })
            CREATE (far3:FacturaAR:TreasuryShield184997 {
                folio: 'FAR-303', fecha_vencimiento: date('2026-09-20'),
                saldo: 42000.00, estatus: 'A'
            })
            CREATE (far4:FacturaAR:TreasuryShield184997 {
                folio: 'FAR-304', fecha_vencimiento: date('2026-08-10'),
                saldo: 28000.00, estatus: 'A'
            })
            CREATE (cli1)-[:DEBE]->(far1)
            CREATE (cli1)-[:DEBE]->(far2)
            CREATE (cli2)-[:DEBE]->(far3)
            CREATE (cli2)-[:DEBE]->(far4)
            """
            session.run(query_seed)

    def auditar_conciliacion_bancaria(self):
        query = """
        MATCH (m:MovimientoBancario:TreasuryShield184997)
        OPTIONAL MATCH (m)-[:CONCILIADO_CON]->(doc)
        WITH m, doc
        WHERE doc IS NULL OR abs(m.monto - doc.monto) > 0.01
        RETURN m.ref_spei AS referencia_spei,
               toString(m.fecha) AS fecha,
               m.tipo AS tipo_movimiento,
               m.monto AS monto_banco,
               coalesce(doc.folio, 'SIN_REGISTRO_ERP') AS folio_erp,
               coalesce(doc.monto, 0.0) AS monto_erp,
               round(m.monto - coalesce(doc.monto, 0.0), 2) AS diferencia,
               CASE
                   WHEN doc IS NULL THEN 'PARTIDA_SIN_RESPALDO_ERP'
                   ELSE 'DIFERENCIA_EN_MONTO'
               END AS tipo_hallazgo
        ORDER BY m.ref_spei
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query)]

    def auditar_pagos_duplicados_ap(self):
        query = """
        MATCH (p:Proveedor:TreasuryShield184997)-[:RECIBIO_PAGO]->(p1:PagoAP),
              (p)-[:RECIBIO_PAGO]->(p2:PagoAP)
        WHERE p1.folio < p2.folio
          AND abs(p1.monto - p2.monto) < 0.01
          AND abs(duration.inDays(p1.fecha, p2.fecha).days) <= $ventana_dias
        RETURN p.rfc AS rfc_proveedor,
               p.nombre AS proveedor,
               p1.folio AS folio_pago_1,
               toString(p1.fecha) AS fecha_pago_1,
               p2.folio AS folio_pago_2,
               toString(p2.fecha) AS fecha_pago_2,
               p1.monto AS monto_duplicado,
               abs(duration.inDays(p1.fecha, p2.fecha).days) AS dias_diferencia,
               'BLOQUEAR_Y_VERIFICAR_DUPLICIDAD' AS accion_recomendada
        """
        with self.driver.session() as session:
            return [
                dict(record)
                for record in session.run(query, ventana_dias=VENTANA_DUPLICADOS_DIAS)
            ]

    def auditar_cuentas_clabe_compartidas(self):
        query = """
        MATCH (p:Proveedor:TreasuryShield184997)-[:USA_CUENTA]->(c:CuentaBancaria:TreasuryShield184997)
        WITH c, collect({rfc: p.rfc, nombre: p.nombre}) AS proveedores
        WHERE size(proveedores) > 1
        RETURN c.clabe AS clabe,
               c.banco AS banco,
               size(proveedores) AS total_proveedores_vinculados,
               proveedores,
               'ALERTA_ANTIFRAUDE_CLABE_COMPARTIDA' AS accion_recomendada
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query)]

    def auditar_aging_y_dunning_ar(self):
        query = """
        MATCH (c:Cliente:TreasuryShield184997)-[:DEBE]->(f:FacturaAR)
        WHERE f.estatus = 'A' AND f.saldo > 0
        WITH c, f, duration.inDays(f.fecha_vencimiento, date($fecha_corte)).days AS dias_vencido
        WHERE dias_vencido > 0
        WITH c, f, dias_vencido,
             CASE
                 WHEN dias_vencido <= 30 THEN '01-30 DIAS'
                 WHEN dias_vencido <= 60 THEN '31-60 DIAS'
                 WHEN dias_vencido <= 90 THEN '61-90 DIAS'
                 ELSE '+90 DIAS'
             END AS rango_aging,
             CASE
                 WHEN dias_vencido <= 30 THEN 0.05
                 WHEN dias_vencido <= 60 THEN 0.20
                 WHEN dias_vencido <= 90 THEN 0.50
                 ELSE 0.85
             END AS tasa_reserva,
             CASE
                 WHEN dias_vencido <= 30 THEN 'NIVEL_1_RECORDATORIO_AMISTOSO'
                 WHEN dias_vencido <= 60 THEN 'NIVEL_2_AVISO_FORMAL_COBRANZA'
                 WHEN dias_vencido <= 90 THEN 'NIVEL_3_BLOQUEO_TEMPORAL_CREDITO'
                 ELSE 'NIVEL_4_ESCALAMIENTO_LEGAL'
             END AS accion_dunning
        RETURN c.rfc AS rfc_cliente,
               c.nombre AS cliente,
               f.folio AS folio_factura,
               toString(f.fecha_vencimiento) AS fecha_vencimiento,
               dias_vencido,
               rango_aging,
               f.saldo AS saldo_abierto,
               round(f.saldo * tasa_reserva, 2) AS reserva_incobrable,
               accion_dunning
        ORDER BY dias_vencido DESC
        """
        with self.driver.session() as session:
            return [
                dict(record)
                for record in session.run(query, fecha_corte=FECHA_CORTE)
            ]

    def auditar_exposicion_grupo_corporativo(self):
        query = """
        MATCH (g:GrupoCorporativo:TreasuryShield184997)<-[:PERTENECE_A]-(c:Cliente)-[:DEBE]->(f:FacturaAR)
        WHERE f.estatus = 'A' AND f.saldo > 0
        WITH g,
             collect(DISTINCT c.nombre) AS clientes_con_saldo,
             round(sum(f.saldo), 2) AS exposicion_total
        WHERE exposicion_total > g.limite_credito_grupal
        RETURN g.codigo AS codigo_grupo,
               g.nombre AS grupo_corporativo,
               clientes_con_saldo,
               g.limite_credito_grupal AS limite_grupal,
               exposicion_total,
               round(exposicion_total - g.limite_credito_grupal, 2) AS exceso_credito,
               'BLOQUEAR_NUEVOS_PEDIDOS_DEL_GRUPO' AS accion_recomendada
        """
        with self.driver.session() as session:
            return [dict(record) for record in session.run(query)]

    def ejecutar_auditoria_completa(self):
        self.inicializar_grafo_prueba()
        aging = self.auditar_aging_y_dunning_ar()
        total_reserva = round(sum(item["reserva_incobrable"] for item in aging), 2)

        reporte = {
            "agente": "TreasuryShield AR/AP",
            "matricula": "184997",
            "fecha_corte": FECHA_CORTE,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "resumen": {
                "reserva_total_incobrable_ar": total_reserva
            },
            "hallazgos": {
                "conciliacion_bancaria_descuadres": self.auditar_conciliacion_bancaria(),
                "alertas_pagos_duplicados_ap": self.auditar_pagos_duplicados_ap(),
                "alertas_clabe_compartida_ap": self.auditar_cuentas_clabe_compartidas(),
                "aging_y_plan_dunning_ar": aging,
                "alertas_exposicion_grupo_corporativo": self.auditar_exposicion_grupo_corporativo(),
            },
        }
        return reporte


if __name__ == "__main__":
    agent = TreasuryShieldARAPAgent(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    try:
        resultado = agent.ejecutar_auditoria_completa()
        output_path = os.path.join("AR&AP", "evidencia_treasury_shield_184997.json")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(resultado, f, indent=2, ensure_ascii=False)

        print("=== EJECUCION EXITOSA: TreasuryShield AR/AP (184997) ===")
        print(json.dumps(resultado, indent=2, ensure_ascii=False))
    finally:
        agent.close()
