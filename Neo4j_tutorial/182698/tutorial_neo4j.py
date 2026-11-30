"""
Tutorial de Neo4j (DataCamp) - version reducida para GitHub Actions
Matricula: 182698

Reproduce los pasos del tutorial "Neo4j Tutorial: Using And Querying Graph
Databases in Python" con un grafo de futbol pequeno:
  1. Conectarse a Neo4j con el driver de Python (verify_connectivity)
  2. Crear indices
  3. Ingerir datos por lotes con UNWIND y MERGE
  4. Consultar con parametros ($tournament, $limit) usando execute_query
  5. Escribir con CREATE (nuevo entrenador) y leer los contadores
  6. Transaccion de lectura con session.execute_read

Variables de entorno: NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD
"""
import os
import time

from neo4j import GraphDatabase
from neo4j.time import DateTime

PARTIDOS = [
    {"id": "2022-11-24_Brazil_Serbia", "date": "2022-11-24", "home_team": "Brazil",
     "away_team": "Serbia", "home_score": 2, "away_score": 0, "tournament": "FIFA World Cup"},
    {"id": "2022-11-28_Brazil_Switzerland", "date": "2022-11-28", "home_team": "Brazil",
     "away_team": "Switzerland", "home_score": 1, "away_score": 0, "tournament": "FIFA World Cup"},
    {"id": "2022-11-22_Argentina_Mexico", "date": "2022-11-26", "home_team": "Argentina",
     "away_team": "Mexico", "home_score": 2, "away_score": 0, "tournament": "FIFA World Cup"},
    {"id": "2024-06-20_Spain_Italy", "date": "2024-06-20", "home_team": "Spain",
     "away_team": "Italy", "home_score": 1, "away_score": 0, "tournament": "UEFA Euro"},
    {"id": "2024-06-14_Germany_Scotland", "date": "2024-06-14", "home_team": "Germany",
     "away_team": "Scotland", "home_score": 5, "away_score": 1, "tournament": "UEFA Euro"},
    {"id": "2024-06-26_Spain_Georgia", "date": "2024-06-30", "home_team": "Spain",
     "away_team": "Georgia", "home_score": 4, "away_score": 1, "tournament": "UEFA Euro"},
]

INDICES = [
    "CREATE INDEX IF NOT EXISTS FOR (t:Team) ON (t.name)",
    "CREATE INDEX IF NOT EXISTS FOR (m:Match) ON (m.id)",
    "CREATE INDEX IF NOT EXISTS FOR (t:Tournament) ON (t.name)",
]

QUERY_INGESTA = """
UNWIND $batch AS row
MERGE (m:Match {id: row.id})
SET m.date = date(row.date), m.home_score = row.home_score, m.away_score = row.away_score
MERGE (home:Team {name: row.home_team})
MERGE (away:Team {name: row.away_team})
MERGE (t:Tournament {name: row.tournament})
MERGE (home)-[:PLAYED_HOME]->(m)
MERGE (away)-[:PLAYED_AWAY]->(m)
MERGE (m)-[:PART_OF]->(t)
WITH m, home, away, row.home_score AS hs, row.away_score AS aws
FOREACH (_ IN CASE WHEN hs > aws THEN [1] ELSE [] END |
    MERGE (home)-[:WON]->(m)
    MERGE (away)-[:LOST]->(m))
FOREACH (_ IN CASE WHEN hs < aws THEN [1] ELSE [] END |
    MERGE (away)-[:WON]->(m)
    MERGE (home)-[:LOST]->(m))
FOREACH (_ IN CASE WHEN hs = aws THEN [1] ELSE [] END |
    MERGE (home)-[:DREW]->(m)
    MERGE (away)-[:DREW]->(m))
"""

QUERY_MAS_VICTORIAS = """
MATCH (t:Team)-[:WON]->(m:Match)-[:PART_OF]->(:Tournament {name: $tournament})
RETURN t.name AS Team, COUNT(m) AS MatchesWon
ORDER BY MatchesWon DESC
LIMIT $limit
"""


def conectar(uri, usuario, password, reintentos=30, espera=2):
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


def add_new_coach(driver, coach_name, team_name, start_date, end_date):
    query = """
    MATCH (t:Team {name: $team_name})
    CREATE (c:Coach {name: $coach_name})
    CREATE (c)-[r:COACHES]->(t)
    SET r.start_date = $start_date
    SET r.end_date = $end_date
    """
    resultado = driver.execute_query(
        query, coach_name=coach_name, team_name=team_name,
        start_date=start_date, end_date=end_date,
    )
    return resultado.summary.counters


def partidos_ganados(tx, equipo):
    resultado = tx.run(
        "MATCH (:Team {name: $equipo})-[:WON]->(m:Match) RETURN COUNT(m) AS ganados",
        equipo=equipo,
    )
    return resultado.single()["ganados"]


def main():
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    usuario = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password123")

    driver = conectar(uri, usuario, password)
    print("Connection successful!")

    with driver.session() as session:
        for indice in INDICES:
            session.run(indice)
        print("Indexes created.")
        session.run(QUERY_INGESTA, batch=PARTIDOS)
        print(f"Data ingestion completed! ({len(PARTIDOS)} partidos)")

    # Consultas con parametros
    for torneo, esperado in [("FIFA World Cup", "Brazil"), ("UEFA Euro", "Spain")]:
        registros, _, _ = driver.execute_query(
            QUERY_MAS_VICTORIAS, tournament=torneo, limit=3)
        print(torneo)
        for r in registros:
            print("  ", r.data())
        assert registros[0]["Team"] == esperado, registros[0].data()
        assert registros[0]["MatchesWon"] == 2, registros[0].data()

    # Escritura con CREATE
    contadores = add_new_coach(driver, "Lionel Scaloni", "Argentina",
                               DateTime(2018, 6, 1), None)
    print(f"Nodes created: {contadores.nodes_created}")
    print(f"Relationships created: {contadores.relationships_created}")
    assert contadores.nodes_created == 1
    assert contadores.relationships_created == 1

    # Transaccion de lectura
    with driver.session() as session:
        ganados = session.execute_read(partidos_ganados, "Brazil")
    print("Brazil partidos ganados:", ganados)
    assert ganados == 2

    driver.close()
    print("Tutorial de Neo4j completado correctamente")


if __name__ == "__main__":
    main()
