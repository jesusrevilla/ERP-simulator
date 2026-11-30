"""4.2 Integración: repite eventos_ejemplo.json con PostgreSQL, Neo4j y MongoDB reales.

Reinicia los datos de ReCap (esquema recap, nodos de ReCap y base recap de MongoDB).
Si faltan las librerías de las bases de datos o las bases no responden, las pruebas se omiten.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("psycopg2")
pytest.importorskip("pymongo")
pytest.importorskip("neo4j")

CARPETA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(CARPETA))

from recap import config  # noqa: E402
from recap.bitacora import Bitacora  # noqa: E402
from recap.grafo import Grafo  # noqa: E402
from recap.procesador import Procesador  # noqa: E402
from recap.repositorio import Repositorio  # noqa: E402
from recap_fakes import crear_entorno  # noqa: E402

RUTA_EVENTOS = CARPETA / "eventos_ejemplo.json"


def _cargar_main():
    """Carga main.py con un nombre propio para no chocar con otro módulo llamado main."""
    spec = importlib.util.spec_from_file_location("recap_main", CARPETA / "main.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _conectar():
    """Abre las tres conexiones; si alguna falla, cierra las que ya abrió y relanza el error."""
    abiertas = []
    try:
        repo = Repositorio(config.PG)
        abiertas.append(repo)
        grafo = Grafo(**config.NEO4J)
        abiertas.append(grafo)
        grafo.driver.verify_connectivity()
        bitacora = Bitacora(config.MONGO_URI, config.MONGO_DB)
        abiertas.append(bitacora)
        bitacora.cliente.admin.command("ping")
    except Exception:
        for conexion in abiertas:
            conexion.cerrar()
        raise
    return repo, grafo, bitacora


@pytest.fixture(scope="module")
def entorno():
    try:
        repo, grafo, bitacora = _conectar()
    except Exception as error:
        pytest.skip(f"Bases de datos no disponibles: {error}")
    try:
        principal = _cargar_main()
        principal.preparar_esquema(repo)
        principal.preparar_grafo(repo, grafo)
        bitacora.reiniciar()
        eventos = json.loads(RUTA_EVENTOS.read_text(encoding="utf-8"))

        procesador = Procesador(repo, grafo, bitacora, config.HORIZONTE_DIAS)
        reales = {ev["id"]: procesador.procesar(ev) for ev in eventos}

        _, _, _, procesador_simulado = crear_entorno()
        simulados = {ev["id"]: procesador_simulado.procesar(ev) for ev in eventos}

        yield {"repo": repo, "grafo": grafo, "bitacora": bitacora, "reales": reales, "simulados": simulados}
    finally:
        bitacora.cerrar()
        grafo.cerrar()
        repo.cerrar()


def firma(resultado):
    alt = resultado["alternativa"]
    return (resultado["resultado"], resultado["reglas"], resultado["escalado"],
            resultado.get("ordenes_afectadas"),
            (alt["tipo"], alt["recurso"], alt["inicio"]) if alt else None)


def test_resultados_con_bases_reales_iguales_a_los_simulados(entorno):
    for id_evento, real in entorno["reales"].items():
        assert firma(real) == firma(entorno["simulados"][id_evento]), id_evento


def test_postgresql_conteos_finales(entorno):
    # 6 recursos semilla + ENS-03; 2 asignaciones semilla + 1 aprobada + 9 bloqueadas; 1 mantenimiento nuevo
    assert entorno["repo"].contar_tablas() == {
        "calendario": 1, "turno": 5, "dia_no_laboral": 1, "recurso": 7,
        "capacidad_recurso": 7, "mantenimiento": 2, "asignacion": 12}


def test_mongodb_bitacora(entorno):
    bitacora = entorno["bitacora"]
    assert bitacora.resumen() == {"eventos": 48, "decisiones": 17, "notificaciones": 20, "auditoria": 15}
    assert bitacora.notificaciones_por_tipo() == {
        "bloqueo": 9, "escalamiento": 5, "impacto": 2, "recomendacion": 4}
    assert bitacora.db.eventos.count_documents({"eventType": "Resource.ValidationFailed"}) == 4
    assert bitacora.db.eventos.count_documents({"eventType": "Resource.ConflictDetected"}) == 9


def test_neo4j_grafo_sincronizado(entorno):
    grafo = entorno["grafo"]
    estado_op01 = grafo._run("MATCH (r:Recurso {codigo: 'OP-01'}) RETURN r.estado AS estado")
    assert estado_op01[0]["estado"] == "mantenimiento"
    calendario = grafo._run(
        "MATCH (:Recurso {codigo: 'ENS-03'})-[:USA_CALENDARIO]->(c:Calendario) RETURN c.nombre AS nombre")
    assert calendario[0]["nombre"] == "Matutino"
    assert grafo.contar_nodos()["Mantenimiento"] == 2
    assert grafo.sustitutos("ENS-01") == ["ENS-02"]
    assert {uso["orden"] for uso in grafo.donde_se_usa("ENS-01")} == {"OC-1001", "OC-1002"}
