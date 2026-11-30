"""Prueba de integración contra Neo4j real.

Se ejecuta solo si AGENTE_RUTAS_NEO4J=1 (lo define el workflow
agente_rutas_175329.yml, que levanta el servicio neo4j:5.26-community).
Valida que cada consulta Cypher dé el mismo resultado que el cálculo de
referencia y que las decisiones queden guardadas en el grafo.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(os.getenv("AGENTE_RUTAS_NEO4J") != "1",
                                reason="Requiere Neo4j (AGENTE_RUTAS_NEO4J=1)")


@pytest.fixture
def driver(escenario):
    import grafo
    d = grafo.conectar()
    grafo.cargar_grafo(d, escenario)
    yield d
    d.close()


def test_cypher_coincide_con_referencia(driver, escenario):
    import grafo
    from agente_cuellos_botella import comparar, tablas_referencia
    tablas = grafo.leer_tablas(driver, escenario["periodo"]["codigo"])
    assert comparar(tablas, tablas_referencia(escenario)) == []


def test_grafo_tiene_la_estructura_esperada(driver):
    import grafo
    conteo = grafo.contar_grafo(driver)
    nodos = {n["etiqueta"]: n["total"] for n in conteo["nodos"]}
    rels = {r["tipo"]: r["total"] for r in conteo["relaciones"]}
    assert nodos["CentroTrabajo"] == 5
    assert nodos["Operacion"] == 6
    assert nodos["OrdenProduccion"] == 6
    assert rels["SIGUIENTE"] == 4
    assert rels["ALTERNATIVA"] == 4


def test_la_carga_es_idempotente(driver, escenario):
    import grafo
    grafo.cargar_grafo(driver, escenario)
    nodos = {n["etiqueta"]: n["total"] for n in grafo.contar_grafo(driver)["nodos"]}
    assert nodos["Operacion"] == 6


def test_decisiones_se_guardan_en_el_grafo(driver, escenario, tmp_path):
    from agente_cuellos_botella import ejecutar
    from pathlib import Path
    r = ejecutar("neo4j", Path(__file__).resolve().parents[1] / "datos" / "escenario_rutas.json", tmp_path)
    assert r["verificacion_cypher"]["coincide"]
    guardadas = {d["id"]: d for d in r["decisiones_en_grafo"]}
    reasignacion = next(d for d in guardadas.values() if d["tipo"] == "REASIGNACION")
    assert (reasignacion["orden"], reasignacion["destino"]) == ("OP-102", "CT-ENS-02")
