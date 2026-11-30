"""Configuración de conexiones. Los valores por defecto coinciden con docker-compose.yml."""
import os

PG = {
    "host": os.getenv("RECAP_PG_HOST", "localhost"),
    "port": int(os.getenv("RECAP_PG_PORT", "5432")),
    "user": os.getenv("RECAP_PG_USER", "erp"),
    "password": os.getenv("RECAP_PG_PASSWORD", "erp123"),
    "dbname": os.getenv("RECAP_PG_DB", "erp_db"),
}

MONGO_URI = os.getenv("RECAP_MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("RECAP_MONGO_DB", "recap")

NEO4J = {
    "uri": os.getenv("RECAP_NEO4J_URI", "bolt://localhost:7687"),
    "usuario": os.getenv("RECAP_NEO4J_USER", "neo4j"),
    "clave": os.getenv("RECAP_NEO4J_PASSWORD", "SuperPassword123"),
}


HORIZONTE_DIAS = int(os.getenv("RECAP_HORIZONTE_DIAS", "7"))
