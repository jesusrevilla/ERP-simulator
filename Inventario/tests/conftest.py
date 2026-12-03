"""Configuración común de las pruebas del módulo de Inventario.

Todas las pruebas corren contra la base creada con Inventario/00_run_all.sql.
Variables: PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE (default erp).
"""

import os

import psycopg2
import pytest

DB = dict(
    host=os.getenv("PGHOST", "localhost"),
    port=int(os.getenv("PGPORT", "5432")),
    dbname=os.getenv("PGDATABASE", "erp"),
    user=os.getenv("PGUSER", "postgres"),
    password=os.getenv("PGPASSWORD", "postgres"),
)


@pytest.fixture()
def tx():
    """Conexión en una transacción que se descarta al final (no deja datos)."""
    conn = psycopg2.connect(**DB)
    try:
        with conn.cursor() as cur:
            cur.execute("SET search_path = erp, public")
        yield conn
    finally:
        conn.rollback()
        conn.close()
