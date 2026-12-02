"""
Agente Inteligente de Monitoreo SLA, Gestión de Incidencias POD y Selección de Transportistas OTIF
Matrícula: 177886 | Issue #395 (Inteligencia Artificial - Recibos y Entregas)

Integración:
- PostgreSQL: lectura de vista vw_guias_riesgo_sla_177886 e incidencias_entrega_177886
- Neo4j (Knowledge Graph): ranking OTIF de transportistas por zona de entrega
- MongoDB: registro trazable de alertas y decisiones en 'decisiones_sla_177886'
"""

from datetime import datetime, timezone
import json
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from neo4j import GraphDatabase
from pymongo import MongoClient

PROYECTO_TAG = "177886"


class DeliverySLAAgent:
    """Sistema experto + planeación logística sobre PostgreSQL, Neo4j y MongoDB."""

    def __init__(self, horas_alerta_sla: float = 12.0, tasa_otif_minima: float = 80.0):
        self.horas_alerta_sla = horas_alerta_sla
        self.tasa_otif_minima = tasa_otif_minima

    @staticmethod
    def _get_postgres_conn():
        return psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            dbname=os.getenv("POSTGRES_DB", "erpdb"),
            user=os.getenv("POSTGRES_USER", "erp"),
            password=os.getenv("POSTGRES_PASSWORD", "erp"),
        )

    @staticmethod
    def _get_neo4j_driver():
        host = os.getenv("NEO4J_HOST", "localhost")
        port = os.getenv("NEO4J_PORT", "7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        return GraphDatabase.driver(f"bolt://{host}:{port}", auth=(user, password))

    @staticmethod
    def _get_mongo_client():
        host = os.getenv("MONGO_HOST", "localhost")
        port = int(os.getenv("MONGO_PORT", "27017"))
        client = MongoClient(f"mongodb://{host}:{port}/", serverSelectionTimeoutMS=5000)
        db = client[os.getenv("MONGO_DB", "erpdb")]
        return client, db

    # ------------------------------------------------------------------
    # 1. PERCEPCIÓN (LECTURA DE POSTGRESQL Y NEO4J)
    # ------------------------------------------------------------------
    def percibir_guias_e_incidencias(self):
        """Obtiene guías activas EN_TRANSITO e incidencias POD abiertas desde PostgreSQL."""
        conn = self._get_postgres_conn()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM vw_guias_riesgo_sla_177886")
                guias = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    """
                    SELECT
                        inc.incidencia_id,
                        inc.folio_incidencia,
                        g.folio_guia,
                        g.folio_entrega_ref,
                        g.cliente,
                        t.codigo AS transportista_codigo,
                        t.nombre AS transportista,
                        z.codigo_zona,
                        z.nombre AS zona,
                        inc.tipo_incidencia,
                        inc.bultos_faltantes,
                        inc.estatus,
                        inc.fecha_registro
                    FROM incidencias_entrega_177886 inc
                    JOIN guias_embarque_177886 g ON g.guia_id = inc.guia_id
                    JOIN transportistas_177886 t ON t.transportista_id = inc.transportista_id
                    JOIN zonas_entrega_177886 z  ON z.zona_id = g.zona_id
                    WHERE inc.estatus = 'ABIERTA'
                    ORDER BY inc.bultos_faltantes DESC, inc.incidencia_id ASC
                    """
                )
                incidencias = [dict(r) for r in cur.fetchall()]
            return guias, incidencias
        finally:
            conn.close()

    def consultar_transportistas_otif_neo4j(self, codigo_zona: str):
        """Consulta el Knowledge Graph en Neo4j para rankear transportistas por zona (con fallback global)."""
        query_zona = """
        MATCH (t:Transportista {proyecto: $tag})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:DESTINO_ZONA]->(z:ZonaEntrega {codigo_zona: $codigo_zona})
        MATCH (g)-[:CONFIRMADA_CON]->(pod:PruebaEntregaPOD)
        OPTIONAL MATCH (g)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
        WITH
            t,
            count(DISTINCT pod) AS evaluadas,
            sum(CASE WHEN pod.es_otif THEN 1 ELSE 0 END) AS entregas_otif,
            count(DISTINCT inc) AS total_incidencias
        RETURN
            t.codigo AS codigo,
            t.nombre AS transportista,
            t.tipo_servicio AS tipo_servicio,
            evaluadas,
            entregas_otif,
            total_incidencias,
            round((toFloat(entregas_otif) / evaluadas) * 10000) / 100.0 AS tasa_otif_pct
        ORDER BY tasa_otif_pct DESC, total_incidencias ASC, evaluadas DESC
        """
        query_global = """
        MATCH (t:Transportista {proyecto: $tag})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:CONFIRMADA_CON]->(pod:PruebaEntregaPOD)
        OPTIONAL MATCH (g)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
        WITH
            t,
            count(DISTINCT pod) AS evaluadas,
            sum(CASE WHEN pod.es_otif THEN 1 ELSE 0 END) AS entregas_otif,
            count(DISTINCT inc) AS total_incidencias
        RETURN
            t.codigo AS codigo,
            t.nombre AS transportista,
            t.tipo_servicio AS tipo_servicio,
            evaluadas,
            entregas_otif,
            total_incidencias,
            round((toFloat(entregas_otif) / evaluadas) * 10000) / 100.0 AS tasa_otif_pct
        ORDER BY tasa_otif_pct DESC, total_incidencias ASC, evaluadas DESC
        """
        driver = self._get_neo4j_driver()
        try:
            with driver.session() as session:
                res = [dict(r) for r in session.run(query_zona, tag=PROYECTO_TAG, codigo_zona=codigo_zona)]
                if res:
                    return res
                return [dict(r) for r in session.run(query_global, tag=PROYECTO_TAG)]
        finally:
            driver.close()

    # ------------------------------------------------------------------
    # 2. MOTOR DE REGLAS Y PLANEACIÓN (SLA + REENVÍO POD + TRANSPORTISTA)
    # ------------------------------------------------------------------
    def evaluar_guia_sla(self, guia: dict, transportistas_zona: list):
        """Evalúa el riesgo SLA de una guía EN_TRANSITO y sugiere acciones/transportista."""
        horas_restantes = float(guia["horas_restantes"])
        mejor_transportista = transportistas_zona[0] if transportistas_zona else None
        transportistas_riesgosos = [
            t for t in transportistas_zona if t["tasa_otif_pct"] < self.tasa_otif_minima
        ]

        if horas_restantes < 0:
            return {
                "folio_guia": guia["folio_guia"],
                "cliente": guia["cliente"],
                "codigo_zona": guia["codigo_zona"],
                "transportista_actual": guia["transportista_codigo"],
                "horas_restantes": horas_restantes,
                "fecha_compromiso": guia["fecha_compromiso"].isoformat(),
                "severidad": "CRITICO",
                "estado_sla": "SLA_VENCIDO",
                "accion": (
                    f"Escalar a Logística y notificar al cliente {guia['cliente']}: "
                    f"SLA vencido hace {abs(horas_restantes):.2f} horas. "
                    "Evaluar reasignación con transportista de mayor OTIF."
                ),
                "transportista_recomendado": mejor_transportista,
                "transportistas_con_advertencia": transportistas_riesgosos,
            }

        if horas_restantes <= self.horas_alerta_sla:
            return {
                "folio_guia": guia["folio_guia"],
                "cliente": guia["cliente"],
                "codigo_zona": guia["codigo_zona"],
                "transportista_actual": guia["transportista_codigo"],
                "horas_restantes": horas_restantes,
                "fecha_compromiso": guia["fecha_compromiso"].isoformat(),
                "severidad": "ADVERTENCIA",
                "estado_sla": "RIESGO_SLA_PROXIMO",
                "accion": (
                    f"Activar seguimiento preventivo con {guia['transportista']}: "
                    f"restan {horas_restantes:.2f} horas para vencer el SLA."
                ),
                "transportista_recomendado": mejor_transportista,
                "transportistas_con_advertencia": transportistas_riesgosos,
            }

        return {
            "folio_guia": guia["folio_guia"],
            "cliente": guia["cliente"],
            "codigo_zona": guia["codigo_zona"],
            "transportista_actual": guia["transportista_codigo"],
            "horas_restantes": horas_restantes,
            "fecha_compromiso": guia["fecha_compromiso"].isoformat(),
            "severidad": "INFO",
            "estado_sla": "EN_TIEMPO",
            "accion": "Tránsito dentro de ventana SLA; mantener monitoreo regular.",
            "transportista_recomendado": None,
            "transportistas_con_advertencia": [],
        }

    def evaluar_incidencia_pod(self, incidencia: dict, transportistas_zona: list):
        """Genera plan de reenvío compensatorio o seguimiento ante incidencias abiertas en POD."""
        faltantes = int(incidencia["bultos_faltantes"])
        mejor_transportista = transportistas_zona[0] if transportistas_zona else None
        transportistas_riesgosos = [
            t for t in transportistas_zona if t["tasa_otif_pct"] < self.tasa_otif_minima
        ]

        if faltantes > 0:
            return {
                "folio_incidencia": incidencia["folio_incidencia"],
                "folio_guia": incidencia["folio_guia"],
                "cliente": incidencia["cliente"],
                "codigo_zona": incidencia["codigo_zona"],
                "tipo_incidencia": incidencia["tipo_incidencia"],
                "bultos_faltantes": faltantes,
                "severidad": "CRITICO",
                "accion_plan": "REENVIO_COMPENSATORIO",
                "detalle": (
                    f"Programar reenvío compensatorio de {faltantes} bultos para "
                    f"{incidencia['cliente']} asignando al transportista con mejor OTIF en {incidencia['codigo_zona']}."
                ),
                "transportista_recomendado": mejor_transportista,
                "transportistas_con_advertencia": transportistas_riesgosos,
            }

        return {
            "folio_incidencia": incidencia["folio_incidencia"],
            "folio_guia": incidencia["folio_guia"],
            "cliente": incidencia["cliente"],
            "codigo_zona": incidencia["codigo_zona"],
            "tipo_incidencia": incidencia["tipo_incidencia"],
            "bultos_faltantes": 0,
            "severidad": "ADVERTENCIA",
            "accion_plan": "SEGUIMIENTO_RETRASO_SLA",
            "detalle": "Registrar penalización SLA al transportista y documentar causa raíz.",
            "transportista_recomendado": mejor_transportista,
            "transportistas_con_advertencia": transportistas_riesgosos,
        }

    # ------------------------------------------------------------------
    # 3. EJECUCIÓN COMPLETA Y PERSISTENCIA EN MONGODB
    # ------------------------------------------------------------------
    def registrar_reporte_mongodb(self, reporte: dict):
        """Persiste el reporte completo de decisiones del agente en MongoDB."""
        client, db = self._get_mongo_client()
        try:
            col = db["decisiones_sla_177886"]
            doc = dict(reporte)
            res = col.insert_one(doc)
            return str(res.inserted_id)
        finally:
            client.close()

    def ejecutar(self, guardar_en_mongo: bool = True):
        """Ejecuta el ciclo Percepción -> Reglas SLA/POD -> Planeación Neo4j -> Bitácora MongoDB."""
        guias, incidencias = self.percibir_guias_e_incidencias()

        cache_zonas = {}
        def get_ranking_zona(zona: str):
            if zona not in cache_zonas:
                cache_zonas[zona] = self.consultar_transportistas_otif_neo4j(zona)
            return cache_zonas[zona]

        resumen_alertas = {"CRITICO": 0, "ADVERTENCIA": 0, "INFO": 0}
        monitoreo_sla = []
        planes_reposicion = []

        for g in guias:
            ranking = get_ranking_zona(g["codigo_zona"])
            decision = self.evaluar_guia_sla(g, ranking)
            resumen_alertas[decision["severidad"]] += 1
            monitoreo_sla.append(decision)

        for inc in incidencias:
            ranking = get_ranking_zona(inc["codigo_zona"])
            plan = self.evaluar_incidencia_pod(inc, ranking)
            resumen_alertas[plan["severidad"]] += 1
            planes_reposicion.append(plan)

        reporte = {
            "agente": "DeliverySLAAgent",
            "proyecto": PROYECTO_TAG,
            "fecha_ejecucion": datetime.now(timezone.utc).isoformat(),
            "parametros": {
                "horas_alerta_sla": self.horas_alerta_sla,
                "tasa_otif_minima": self.tasa_otif_minima,
            },
            "resumen_alertas": resumen_alertas,
            "monitoreo_sla": monitoreo_sla,
            "planes_reposicion_pod": planes_reposicion,
        }

        if guardar_en_mongo:
            reporte["mongo_document_id"] = self.registrar_reporte_mongodb(reporte)

        return reporte


if __name__ == "__main__":
    agente = DeliverySLAAgent(horas_alerta_sla=12.0, tasa_otif_minima=80.0)
    resultado = agente.ejecutar(guardar_en_mongo=True)
    print("=== [177886] Reporte de Decisiones: DeliverySLAAgent ===")
    print(json.dumps(resultado, indent=2, ensure_ascii=False))
