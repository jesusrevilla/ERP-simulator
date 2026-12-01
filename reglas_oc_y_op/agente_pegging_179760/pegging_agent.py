import argparse
import json
from pathlib import Path
from typing import Dict, Any

from src.pegging_engine import ejecutarPlanReasignacion
from src.db_connection import Neo4jPeggingRepository


def cargarContextoLocalDemo() -> Dict[str, Any]:
    """Escenario exacto de esquema_neo4j.cypher sin modificaciones."""
    return {
        "material": {
            "id": "MP-50",
            "stock_fisico": 90.0,
            "stock_reservado": 10.0,
            "punto_reorden": 120.0,
        },
        "reservas": [
            {
                "id": "OP-100",
                "estado": "Planeada",
                "prioridad": 4,
                "fecha_compromiso": "2026-12-20",
                "cantidad_reservada": 10.0,
            }
        ],
        "ocs": [
            {
                "id": "OC-001",
                "estado": "Pendiente",
                "cantidad_pendiente": 150.0,
                "fecha_estimada_llegada": "2026-12-10",
            }
        ],
    }


class OrderPeggingAgent:
    def __init__(self, usarNeo4j: bool = True) -> None:
        self.usarNeo4j = usarNeo4j
        self.repo = Neo4jPeggingRepository() if usarNeo4j else None

    def procesarContingencia(self, evento: Dict[str, Any]) -> Dict[str, Any]:
        if self.usarNeo4j and self.repo:
            contexto = self.repo.obtenerContextoMaterial(evento["idMaterial"])
            fuente = "Neo4j (esquema_neo4j.cypher)"
        else:
            contexto = cargarContextoLocalDemo()
            fuente = "Simulacion Local"

        plan = ejecutarPlanReasignacion(
            opCritica=evento,
            material=contexto["material"],
            reservasActivas=contexto["reservas"],
            ocsEnTransito=contexto["ocs"],
        )

        return {
            "evento": evento["eventoId"],
            "fuenteDatos": fuente,
            "planGenerado": plan,
        }

    def cerrar(self) -> None:
        if self.repo:
            self.repo.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente de Order Pegging y Reasignación por Prioridad")
    parser.add_argument(
        "--evento",
        type=str,
        default="data/evento_contingencia.json",
        help="Ruta al archivo JSON de contingencia",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Ejecuta el motor sin conectar a Neo4j",
    )
    args = parser.parse_args()

    with Path(args.evento).open("r", encoding="utf-8") as archivo:
        evento = json.load(archivo)

    agente = OrderPeggingAgent(usarNeo4j=not args.local)
    try:
        salida = agente.procesarContingencia(evento)
        print(json.dumps(salida, indent=2, ensure_ascii=False))
    finally:
        agente.cerrar()


if __name__ == "__main__":
    main()
