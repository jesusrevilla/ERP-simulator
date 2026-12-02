"""
Pipeline de Base de Datos Políglota (PostgreSQL + Neo4j + MongoDB)
Matrícula: 177886 | Issue #394 (Recibos y Entregas - Envíos, POD y OTIF)
"""

from datetime import datetime, timezone
from pathlib import Path
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from neo4j import GraphDatabase
from pymongo import MongoClient

BASE_DIR = Path(__file__).resolve().parent
PROYECTO_TAG = "177886"


def get_postgres_conn():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "erpdb"),
        user=os.getenv("POSTGRES_USER", "erp"),
        password=os.getenv("POSTGRES_PASSWORD", "erp"),
    )


def get_neo4j_driver():
    host = os.getenv("NEO4J_HOST", "localhost")
    port = os.getenv("NEO4J_PORT", "7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password")
    return GraphDatabase.driver(f"bolt://{host}:{port}", auth=(user, password))


def get_mongo_db():
    host = os.getenv("MONGO_HOST", "localhost")
    port = int(os.getenv("MONGO_PORT", "27017"))
    client = MongoClient(f"mongodb://{host}:{port}/", serverSelectionTimeoutMS=5000)
    db_name = os.getenv("MONGO_DB", "erpdb")
    return client, client[db_name]


def load_postgres():
    """Ejecuta el DDL y los datos semilla en PostgreSQL."""
    schema_sql = (BASE_DIR / "schema_177886.sql").read_text(encoding="utf-8")
    seed_sql = (BASE_DIR / "seed_177886.sql").read_text(encoding="utf-8")

    conn = get_postgres_conn()
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute(seed_sql)
    finally:
        conn.close()


def sync_neo4j():
    """Sincroniza transportistas, zonas, guías, POD e incidencias hacia Neo4j."""
    conn = get_postgres_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM transportistas_177886")
            transportistas = cur.fetchall()

            cur.execute("SELECT * FROM zonas_entrega_177886")
            zonas = cur.fetchall()

            cur.execute(
                """
                SELECT g.*, t.codigo AS transportista_codigo, z.codigo_zona
                  FROM guias_embarque_177886 g
                  JOIN transportistas_177886 t ON t.transportista_id = g.transportista_id
                  JOIN zonas_entrega_177886 z  ON z.zona_id = g.zona_id
                """
            )
            guias = cur.fetchall()

            cur.execute(
                """
                SELECT pod.*, g.folio_guia
                  FROM pruebas_entrega_pod_177886 pod
                  JOIN guias_embarque_177886 g ON g.guia_id = pod.guia_id
                """
            )
            pods = cur.fetchall()

            cur.execute(
                """
                SELECT inc.*, g.folio_guia
                  FROM incidencias_entrega_177886 inc
                  JOIN guias_embarque_177886 g ON g.guia_id = inc.guia_id
                """
            )
            incidencias = cur.fetchall()
    finally:
        conn.close()

    driver = get_neo4j_driver()
    try:
        with driver.session() as session:
            # Limpieza aislada solo de los nodos de este proyecto
            session.run(
                "MATCH (n {proyecto: $tag}) DETACH DELETE n",
                tag=PROYECTO_TAG,
            )

            for t in transportistas:
                session.run(
                    """
                    CREATE (:Transportista {
                        proyecto: $tag,
                        transportista_id: $transportista_id,
                        codigo: $codigo,
                        nombre: $nombre,
                        tipo_servicio: $tipo_servicio,
                        activo: $activo
                    })
                    """,
                    tag=PROYECTO_TAG,
                    transportista_id=t["transportista_id"],
                    codigo=t["codigo"],
                    nombre=t["nombre"],
                    tipo_servicio=t["tipo_servicio"],
                    activo=t["activo"],
                )

            for z in zonas:
                session.run(
                    """
                    CREATE (:ZonaEntrega {
                        proyecto: $tag,
                        zona_id: $zona_id,
                        codigo_zona: $codigo_zona,
                        nombre: $nombre,
                        sla_horas_max: $sla_horas_max
                    })
                    """,
                    tag=PROYECTO_TAG,
                    zona_id=z["zona_id"],
                    codigo_zona=z["codigo_zona"],
                    nombre=z["nombre"],
                    sla_horas_max=z["sla_horas_max"],
                )

            for g in guias:
                session.run(
                    """
                    MATCH (t:Transportista {proyecto: $tag, codigo: $transportista_codigo})
                    MATCH (z:ZonaEntrega {proyecto: $tag, codigo_zona: $codigo_zona})
                    CREATE (guia:GuiaEmbarque {
                        proyecto: $tag,
                        folio_guia: $folio_guia,
                        folio_entrega_ref: $folio_entrega_ref,
                        cliente: $cliente,
                        bultos_enviados: $bultos_enviados,
                        fecha_despacho: $fecha_despacho,
                        fecha_compromiso: $fecha_compromiso,
                        estatus: $estatus
                    })
                    CREATE (t)-[:OPERA_GUIA]->(guia)
                    CREATE (guia)-[:DESTINO_ZONA]->(z)
                    """,
                    tag=PROYECTO_TAG,
                    transportista_codigo=g["transportista_codigo"],
                    codigo_zona=g["codigo_zona"],
                    folio_guia=g["folio_guia"],
                    folio_entrega_ref=g["folio_entrega_ref"],
                    cliente=g["cliente"],
                    bultos_enviados=g["bultos_enviados"],
                    fecha_despacho=g["fecha_despacho"].isoformat(),
                    fecha_compromiso=g["fecha_compromiso"].isoformat(),
                    estatus=g["estatus"],
                )

            for pod in pods:
                session.run(
                    """
                    MATCH (guia:GuiaEmbarque {proyecto: $tag, folio_guia: $folio_guia})
                    CREATE (p:PruebaEntregaPOD {
                        proyecto: $tag,
                        receptor_nombre: $receptor_nombre,
                        bultos_recibidos: $bultos_recibidos,
                        fecha_entrega_real: $fecha_entrega_real,
                        cumplio_tiempo: $cumplio_tiempo,
                        cumplio_completo: $cumplio_completo,
                        es_otif: $es_otif
                    })
                    CREATE (guia)-[:CONFIRMADA_CON]->(p)
                    """,
                    tag=PROYECTO_TAG,
                    folio_guia=pod["folio_guia"],
                    receptor_nombre=pod["receptor_nombre"],
                    bultos_recibidos=pod["bultos_recibidos"],
                    fecha_entrega_real=pod["fecha_entrega_real"].isoformat(),
                    cumplio_tiempo=pod["cumplio_tiempo"],
                    cumplio_completo=pod["cumplio_completo"],
                    es_otif=pod["es_otif"],
                )

            for inc in incidencias:
                session.run(
                    """
                    MATCH (guia:GuiaEmbarque {proyecto: $tag, folio_guia: $folio_guia})
                    CREATE (i:IncidenciaEntrega {
                        proyecto: $tag,
                        folio_incidencia: $folio_incidencia,
                        tipo_incidencia: $tipo_incidencia,
                        bultos_faltantes: $bultos_faltantes,
                        estatus: $estatus
                    })
                    CREATE (guia)-[:GENERO_INCIDENCIA]->(i)
                    """,
                    tag=PROYECTO_TAG,
                    folio_guia=inc["folio_guia"],
                    folio_incidencia=inc["folio_incidencia"],
                    tipo_incidencia=inc["tipo_incidencia"],
                    bultos_faltantes=inc["bultos_faltantes"],
                    estatus=inc["estatus"],
                )
    finally:
        driver.close()


def seed_mongodb_pod_evidences():
    """Registra las evidencias digitales JSON de cada POD en MongoDB."""
    conn = get_postgres_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    g.folio_guia,
                    g.folio_entrega_ref,
                    g.cliente,
                    t.codigo AS transportista_codigo,
                    t.nombre AS transportista,
                    z.codigo_zona,
                    g.bultos_enviados,
                    pod.receptor_nombre,
                    pod.bultos_recibidos,
                    pod.fecha_entrega_real,
                    pod.cumplio_tiempo,
                    pod.cumplio_completo,
                    pod.es_otif,
                    inc.folio_incidencia,
                    inc.tipo_incidencia,
                    inc.bultos_faltantes
                FROM pruebas_entrega_pod_177886 pod
                JOIN guias_embarque_177886 g ON g.guia_id = pod.guia_id
                JOIN transportistas_177886 t ON t.transportista_id = g.transportista_id
                JOIN zonas_entrega_177886 z  ON z.zona_id = g.zona_id
                LEFT JOIN incidencias_entrega_177886 inc ON inc.guia_id = g.guia_id
                ORDER BY g.guia_id
                """
            )
            registros = cur.fetchall()
    finally:
        conn.close()

    client, db = get_mongo_db()
    try:
        col = db["evidencias_pod_177886"]
        col.delete_many({})

        documentos = []
        for r in registros:
            doc = {
                "proyecto": PROYECTO_TAG,
                "folio_guia": r["folio_guia"],
                "folio_entrega_ref": r["folio_entrega_ref"],
                "cliente": r["cliente"],
                "codigo_zona": r["codigo_zona"],
                "transportista": {
                    "codigo": r["transportista_codigo"],
                    "nombre": r["transportista"],
                },
                "evidencia_pod": {
                    "receptor": r["receptor_nombre"],
                    "firma_digital_hash": f"SIG-{r['folio_guia']}",
                    "sello_recepcion_valido": True,
                    "bultos_enviados": r["bultos_enviados"],
                    "bultos_recibidos": r["bultos_recibidos"],
                    "fecha_entrega_real": r["fecha_entrega_real"].isoformat(),
                },
                "evaluacion_otif": {
                    "cumplio_tiempo": r["cumplio_tiempo"],
                    "cumplio_completo": r["cumplio_completo"],
                    "es_otif": r["es_otif"],
                },
                "incidencia": {
                    "folio": r["folio_incidencia"],
                    "tipo": r["tipo_incidencia"],
                    "bultos_faltantes": r["bultos_faltantes"] or 0,
                }
                if r["folio_incidencia"]
                else None,
                "fecha_registro": datetime.now(timezone.utc).isoformat(),
            }
            documentos.append(doc)

        if documentos:
            col.insert_many(documentos)
        return len(documentos)
    finally:
        client.close()


def run_pipeline():
    print("=== [177886] Iniciando pipeline de Base de Datos (PostgreSQL + Neo4j + MongoDB) ===")
    load_postgres()
    print("[OK] PostgreSQL: esquema, triggers, procedimiento sp_registrar_pod y datos semilla cargados.")

    sync_neo4j()
    print("[OK] Neo4j: grafo de envíos (Transportista -> Guía -> Zona / POD / Incidencia) sincronizado.")

    total_docs = seed_mongodb_pod_evidences()
    print(f"[OK] MongoDB: {total_docs} evidencias digitales POD registradas en 'evidencias_pod_177886'.")

    conn = get_postgres_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM vw_ranking_otif_transportistas_177886")
            print("\n--- Vista PostgreSQL: vw_ranking_otif_transportistas_177886 ---")
            for row in cur.fetchall():
                print(dict(row))

            cur.execute("SELECT * FROM vw_guias_riesgo_sla_177886")
            print("\n--- Vista PostgreSQL: vw_guias_riesgo_sla_177886 ---")
            for row in cur.fetchall():
                print(dict(row))
    finally:
        conn.close()

    driver = get_neo4j_driver()
    try:
        with driver.session() as session:
            res = session.run(
                """
                MATCH (t:Transportista {proyecto: $tag})-[:OPERA_GUIA]->(g:GuiaEmbarque)-[:CONFIRMADA_CON]->(pod:PruebaEntregaPOD)
                OPTIONAL MATCH (g)-[:GENERO_INCIDENCIA]->(inc:IncidenciaEntrega)
                WITH t,
                     count(DISTINCT pod) AS evaluadas,
                     sum(CASE WHEN pod.es_otif THEN 1 ELSE 0 END) AS entregas_otif,
                     count(DISTINCT inc) AS total_incidencias
                RETURN t.codigo AS codigo, t.nombre AS transportista,
                       evaluadas, entregas_otif, total_incidencias,
                       round((toFloat(entregas_otif) / evaluadas) * 10000) / 100.0 AS tasa_otif_pct
                ORDER BY tasa_otif_pct DESC, total_incidencias ASC
                """,
                tag=PROYECTO_TAG,
            )
            print("\n--- Consulta Neo4j (Cypher): Ranking OTIF de Transportistas ---")
            for record in res:
                print(dict(record))
    finally:
        driver.close()


if __name__ == "__main__":
    run_pipeline()
