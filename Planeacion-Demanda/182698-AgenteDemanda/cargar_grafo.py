"""
Carga grafo_demanda.cypher en Neo4j y valida las consultas del agente.
Agente de Planeacion de Demanda para el MRP - Matricula 182698

Variables de entorno (con valores por defecto para GitHub Actions):
  NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD
"""
import os
import sys
import time
from pathlib import Path

from neo4j import GraphDatabase

RUTA_CYPHER = Path(__file__).with_name("grafo_demanda.cypher")


def _solo_comentarios(sentencia):
    return all(
        linea.strip().startswith("//") or not linea.strip()
        for linea in sentencia.splitlines()
    )


def leer_sentencias(texto):
    """Divide el archivo .cypher en sentencias separadas por ';'."""
    partes = [s.strip() for s in texto.split(";") if s.strip()]
    return [s for s in partes if not _solo_comentarios(s)]


def conectar(uri, usuario, password, reintentos=30, espera=2):
    """Espera a que Neo4j acepte conexiones (el contenedor tarda en arrancar)."""
    ultimo_error = None
    for _ in range(reintentos):
        try:
            driver = GraphDatabase.driver(uri, auth=(usuario, password))
            driver.verify_connectivity()
            return driver
        except Exception as error:  # noqa: BLE001
            ultimo_error = error
            time.sleep(espera)
    raise RuntimeError(f"No se pudo conectar a Neo4j: {ultimo_error}")


def main():
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    usuario = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password123")

    driver = conectar(uri, usuario, password)
    sentencias = leer_sentencias(RUTA_CYPHER.read_text(encoding="utf-8"))
    if len(sentencias) != 6:
        sys.exit(f"Se esperaban 6 sentencias y hay {len(sentencias)}")

    resultados = []
    for numero, sentencia in enumerate(sentencias, 1):
        registros, _, _ = driver.execute_query(sentencia)
        datos = [r.data() for r in registros]
        resultados.append(datos)
        print(f"Sentencia {numero}: {len(datos)} registros")
        for fila in datos:
            print("  ", fila)

    q1, q2, q3 = resultados[3], resultados[4], resultados[5]

    # Q1: la GPU es el componente con mayor faltante (80 unidades)
    assert q1[0]["componente"] == "Graphics Card RTX", q1
    assert q1[0]["faltante"] == 80, q1
    # Q2: solo la GPU esta en riesgo (lead time 45 d > 30 d disponibles)
    assert [r["componente_en_riesgo"] for r in q2] == ["Graphics Card RTX"], q2
    # Q3: tres proveedores deben recibir pedido (80 + 50 + 40 unidades)
    assert sorted(r["unidades_a_pedir"] for r in q3) == [40, 50, 80], q3

    driver.close()
    print("Grafo cargado y consultas validadas correctamente")


if __name__ == "__main__":
    main()
