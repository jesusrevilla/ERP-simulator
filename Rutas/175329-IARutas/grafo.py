"""Conector a Neo4j: ejecuta los archivos .cypher de la carpeta cypher/."""
from __future__ import annotations

import os
from pathlib import Path

from neo4j import GraphDatabase

CARPETA_CYPHER = Path(__file__).parent / "cypher"


def conectar():
    uri = os.getenv("NEO4J_URI") or (
        f"bolt://{os.getenv('NEO4J_HOST', 'localhost')}:{os.getenv('NEO4J_PORT', '7687')}")
    usuario = os.getenv("NEO4J_USER") or os.getenv("NEO4J_USERNAME") or "neo4j"
    clave = os.getenv("NEO4J_PASSWORD", "password")
    driver = GraphDatabase.driver(uri, auth=(usuario, clave))
    driver.verify_connectivity()
    return driver


def sentencias(nombre: str) -> list[str]:
    """Lee un archivo .cypher, quita los comentarios // y lo separa por ';'."""
    texto = (CARPETA_CYPHER / nombre).read_text(encoding="utf-8")
    limpio = "\n".join(l for l in texto.splitlines() if not l.strip().startswith("//"))
    return [s.strip() for s in limpio.split(";") if s.strip()]


def ejecutar(driver, nombre: str, **parametros) -> list[dict]:
    """Ejecuta todas las sentencias del archivo y regresa las filas de la última."""
    filas: list[dict] = []
    with driver.session() as s:
        for sentencia in sentencias(nombre):
            filas = s.run(sentencia, **parametros).data()
    return filas


def cargar_grafo(driver, escenario: dict) -> None:
    ejecutar(driver, "01_restricciones.cypher")
    ejecutar(driver, "02_limpiar.cypher")
    ejecutar(driver, "03_cargar_grafo.cypher",
             periodo=escenario["periodo"],
             centros=escenario["centros_trabajo"],
             rutas=escenario["hojas_ruta"],
             ordenes=escenario["ordenes_produccion"])


def leer_tablas(driver, periodo: str) -> dict:
    return {
        "asignaciones": ejecutar(driver, "04_asignaciones.cypher", periodo=periodo),
        "carga_por_centro": ejecutar(driver, "05_carga_por_centro.cypher", periodo=periodo),
        "alternativas": ejecutar(driver, "06_alternativas.cypher"),
        "flujo_y_throughput": ejecutar(driver, "07_flujo_y_throughput.cypher", periodo=periodo),
    }


def contar_grafo(driver) -> dict:
    with driver.session() as s:
        nodos = s.run("MATCH (n {origen: 'agente_rutas_175329'}) "
                      "RETURN labels(n)[0] AS etiqueta, count(*) AS total ORDER BY etiqueta").data()
        rels = s.run("MATCH ({origen: 'agente_rutas_175329'})-[r]->() "
                     "RETURN type(r) AS tipo, count(*) AS total ORDER BY tipo").data()
    return {"nodos": nodos, "relaciones": rels}


def registrar_decisiones(driver, periodo: str, decisiones: list[dict]) -> list[dict]:
    """Guarda las decisiones en el grafo y regresa la tabla 09c para evidencia."""
    filas = [{
        "id": d["id"], "regla": d["regla"], "tipo": d["tipo"], "severidad": d["severidad"],
        "estado": d["estado"], "detalle": d["detalle"], "centro": d["centro"],
        "folio": d.get("folio"), "centro_destino": d.get("centro_destino"),
    } for d in decisiones]
    ejecutar(driver, "08_registrar_decisiones.cypher", periodo=periodo, decisiones=filas)
    # La consulta (c) de 09_consultas_evidencia.cypher es la última del archivo
    with driver.session() as s:
        return s.run(sentencias("09_consultas_evidencia.cypher")[-1]).data()
