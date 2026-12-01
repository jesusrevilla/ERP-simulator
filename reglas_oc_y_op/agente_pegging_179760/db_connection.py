import os
from typing import Dict, Any
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()


class Neo4jPeggingRepository:
    def __init__(self) -> None:
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "SuperPassword123")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        self.driver.close()

    def obtenerContextoMaterial(self, idMaterial: str) -> Dict[str, Any]:
        queryMaterial = """
        MATCH (m:Material {id: $idMaterial})
        RETURN m.id AS id,
               m.stock_fisico AS stock_fisico,
               m.stock_reservado AS stock_reservado,
               m.punto_reorden AS punto_reorden
        """
        queryReservas = """
        MATCH (op:OrdenProduccion)-[c:CONSUME]->(m:Material {id: $idMaterial})
        WHERE op.estado IN ["Planeada", "En Proceso"]
        RETURN op.id AS id,
               op.estado AS estado,
               CASE WHEN op.estado = "En Proceso" THEN 2 ELSE 4 END AS prioridad,
               "2026-12-20" AS fecha_compromiso,
               CASE
                   WHEN m.stock_reservado < c.cantidad_requerida THEN m.stock_reservado
                   ELSE c.cantidad_requerida
               END AS cantidad_reservada
        """
        queryOCs = """
        MATCH (oc:OrdenCompra)-[i:PIDE]->(m:Material {id: $idMaterial})
        WHERE oc.estado IN ["Pendiente", "Parcialmente Recibida"]
        RETURN oc.id AS id,
               oc.estado AS estado,
               (i.cantidad - coalesce(i.cantidad_recibida, 0.0)) AS cantidad_pendiente,
               toString(date(oc.fecha_creacion) + duration({days: 30})) AS fecha_estimada_llegada
        """
        with self.driver.session() as session:
            matRecord = session.run(queryMaterial, idMaterial=idMaterial).single()
            if not matRecord:
                raise ValueError(f"Material {idMaterial} no encontrado en Neo4j.")

            reservas = [dict(r) for r in session.run(queryReservas, idMaterial=idMaterial)]
            ocs = [dict(r) for r in session.run(queryOCs, idMaterial=idMaterial)]

        return {"material": dict(matRecord), "reservas": reservas, "ocs": ocs}
