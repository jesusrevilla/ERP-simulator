"""
Suite de Pruebas Automatizadas (Base de Datos #394 + Agente IA #395)
Matrícula: 177886
"""

from pathlib import Path
import sys
import psycopg2
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
BD_DIR = ROOT_DIR / "Recibos_y_entregas" / "177886_pod_otif"
IA_DIR = ROOT_DIR / "Recibos_y_entregas" / "177886_agente_sla_otif"

sys.path.insert(0, str(BD_DIR))
sys.path.insert(0, str(IA_DIR))

import db_pipeline_177886 as db_pipe
from agente_sla_otif_177886 import DeliverySLAAgent


@pytest.fixture(scope="module")
def entorno_limpio():
    """Inicializa PostgreSQL, Neo4j y MongoDB con los datos semilla del proyecto."""
    db_pipe.load_postgres()
    db_pipe.sync_neo4j()
    db_pipe.seed_mongodb_pod_evidences()
    yield


# ============================================================================
# PRUEBAS DE BASE DE DATOS (#394 - Envíos, POD y Cumplimiento OTIF)
# ============================================================================

def test_carga_poliglota_postgres_neo4j_mongo(entorno_limpio):
    """Verifica que PostgreSQL, Neo4j y MongoDB contengan los registros esperados."""
    # 1. PostgreSQL: 5 PODs evaluados y 2 incidencias creadas automáticamente
    conn = db_pipe.get_postgres_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM pruebas_entrega_pod_177886")
            assert cur.fetchone()[0] == 5

            cur.execute("SELECT COUNT(*) FROM incidencias_entrega_177886")
            assert cur.fetchone()[0] == 2
    finally:
        conn.close()

    # 2. Neo4j: 9 guías sincronizadas bajo etiqueta proyecto='177886'
    driver = db_pipe.get_neo4j_driver()
    try:
        with driver.session() as session:
            rec = session.run(
                "MATCH (g:GuiaEmbarque {proyecto: '177886'}) RETURN count(g) AS total"
            ).single()
            assert rec["total"] == 9
    finally:
        driver.close()

    # 3. MongoDB: 5 evidencias digitales POD registradas
    client, db = db_pipe.get_mongo_db()
    try:
        total_docs = db["evidencias_pod_177886"].count_documents({"proyecto": "177886"})
        assert total_docs == 5
    finally:
        client.close()


def test_bloqueo_evento_guia_entregada_o_cancelada(entorno_limpio):
    """El trigger debe bloquear nuevos eventos sobre guías ya ENTREGADA o CANCELADA."""
    conn = db_pipe.get_postgres_conn()
    try:
        with conn.cursor() as cur:
            with pytest.raises(psycopg2.Error, match="ENTREGADA"):
                cur.execute(
                    """
                    INSERT INTO eventos_transito_177886 (guia_id, ubicacion, tipo_evento)
                    VALUES (1, 'Ruta Test', 'EN_RUTA')
                    """
                )
        conn.rollback()

        with conn.cursor() as cur:
            with pytest.raises(psycopg2.Error, match="CANCELADA"):
                cur.execute(
                    """
                    INSERT INTO eventos_transito_177886 (guia_id, ubicacion, tipo_evento)
                    VALUES (9, 'Ruta Test', 'EN_RUTA')
                    """
                )
        conn.rollback()
    finally:
        conn.close()


def test_bloqueo_pod_guia_cancelada_o_exceso_bultos(entorno_limpio):
    """El trigger debe bloquear POD en guías CANCELADA o cuando recibidos > enviados."""
    conn = db_pipe.get_postgres_conn()
    try:
        with conn.cursor() as cur:
            with pytest.raises(psycopg2.Error, match="CANCELADA"):
                cur.execute(
                    """
                    INSERT INTO pruebas_entrega_pod_177886
                        (guia_id, receptor_nombre, bultos_recibidos,
                         cumplio_tiempo, cumplio_completo, es_otif)
                    VALUES (9, 'Receptor Error', 5, TRUE, TRUE, TRUE)
                    """
                )
        conn.rollback()

        with conn.cursor() as cur:
            with pytest.raises(psycopg2.Error, match="excede bultos enviados"):
                cur.execute(
                    """
                    INSERT INTO pruebas_entrega_pod_177886
                        (guia_id, receptor_nombre, bultos_recibidos,
                         cumplio_tiempo, cumplio_completo, es_otif)
                    VALUES (8, 'Receptor Error', 30, TRUE, TRUE, TRUE)
                    """
                )
        conn.rollback()
    finally:
        conn.close()


def test_sp_registrar_pod_calculo_otif_e_incidencia(entorno_limpio):
    """Valida que sp_registrar_pod calcule OTIF y genere incidencia automática ante retraso y faltante."""
    conn = db_pipe.get_postgres_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO guias_embarque_177886
                    (folio_guia, folio_entrega_ref, cliente, transportista_id, zona_id,
                     bultos_enviados, fecha_despacho, fecha_compromiso, estatus)
                VALUES (
                    'GUIA-TEST-99', 'ENT-TEST-99', 'Cliente Prueba', 3, 1,
                    10, CURRENT_TIMESTAMP - INTERVAL '26 hours',
                    CURRENT_TIMESTAMP - INTERVAL '2 hours', 'EN_TRANSITO'
                )
                RETURNING guia_id
                """
            )
            nueva_guia_id = cur.fetchone()[0]

            cur.execute(
                "CALL sp_registrar_pod(%s, 'Receptor Test', 7, CURRENT_TIMESTAMP)",
                (nueva_guia_id,),
            )

            cur.execute(
                "SELECT estatus FROM guias_embarque_177886 WHERE guia_id = %s",
                (nueva_guia_id,),
            )
            assert cur.fetchone()[0] == "CON_INCIDENCIA"

            cur.execute(
                """
                SELECT cumplio_tiempo, cumplio_completo, es_otif
                  FROM pruebas_entrega_pod_177886
                 WHERE guia_id = %s
                """,
                (nueva_guia_id,),
            )
            assert cur.fetchone() == (False, False, False)

            cur.execute(
                """
                SELECT folio_incidencia, tipo_incidencia, bultos_faltantes
                  FROM incidencias_entrega_177886
                 WHERE guia_id = %s
                """,
                (nueva_guia_id,),
            )
            assert cur.fetchone() == ("INC-GUIA-TEST-99", "RETRASO_Y_FALTANTE", 3)

        # Revertir para mantener los datos base intactos para las pruebas del agente
        conn.rollback()
    finally:
        conn.close()


# ============================================================================
# PRUEBAS DEL AGENTE DE IA (#395 - DeliverySLAAgent: SLA, POD y Neo4j OTIF)
# ============================================================================

def test_agente_sla_reposicion_pod_y_transportista_neo4j(entorno_limpio):
    """Valida monitoreo SLA, planes de reenvío por faltantes, ranking Neo4j y log MongoDB."""
    agente = DeliverySLAAgent(horas_alerta_sla=12.0, tasa_otif_minima=80.0)
    reporte = agente.ejecutar(guardar_en_mongo=True)

    assert reporte["agente"] == "DeliverySLAAgent"
    assert "mongo_document_id" in reporte

    sla_por_guia = {g["folio_guia"]: g for g in reporte["monitoreo_sla"]}

    # 1. GUIA-177886-006: SLA vencido -> CRITICO, recomienda TR-01 (100% OTIF en ZONA-CTR)
    g6 = sla_por_guia["GUIA-177886-006"]
    assert g6["severidad"] == "CRITICO"
    assert g6["estado_sla"] == "SLA_VENCIDO"
    assert g6["horas_restantes"] < 0
    assert g6["transportista_recomendado"]["codigo"] == "TR-01"

    # 2. GUIA-177886-007: vence en ~6h -> ADVERTENCIA preventiva, recomienda TR-01 en ZONA-NTE
    g7 = sla_por_guia["GUIA-177886-007"]
    assert g7["severidad"] == "ADVERTENCIA"
    assert g7["estado_sla"] == "RIESGO_SLA_PROXIMO"
    assert g7["transportista_recomendado"]["codigo"] == "TR-01"

    # 3. GUIA-177886-008: +30h disponibles -> INFO en tiempo
    g8 = sla_por_guia["GUIA-177886-008"]
    assert g8["severidad"] == "INFO"
    assert g8["estado_sla"] == "EN_TIEMPO"

    # 4. Planes de reenvío compensatorio por faltantes en POD
    planes_por_inc = {p["folio_incidencia"]: p for p in reporte["planes_reposicion_pod"]}
    assert planes_por_inc["INC-GUIA-177886-004"]["accion_plan"] == "REENVIO_COMPENSATORIO"
    assert planes_por_inc["INC-GUIA-177886-004"]["bultos_faltantes"] == 3
    assert planes_por_inc["INC-GUIA-177886-004"]["transportista_recomendado"]["codigo"] == "TR-01"

    assert planes_por_inc["INC-GUIA-177886-005"]["accion_plan"] == "REENVIO_COMPENSATORIO"
    assert planes_por_inc["INC-GUIA-177886-005"]["bultos_faltantes"] == 2
    assert planes_por_inc["INC-GUIA-177886-005"]["transportista_recomendado"]["codigo"] == "TR-01"

    # 5. Persistencia de decisiones en MongoDB
    client, db = db_pipe.get_mongo_db()
    try:
        count = db["decisiones_sla_177886"].count_documents({"proyecto": "177886"})
        assert count >= 1
    finally:
        client.close()
