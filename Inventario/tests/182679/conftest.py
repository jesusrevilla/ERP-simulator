"""Fixtures para las pruebas del componente Inventario (matrícula 182679).

Variable de entorno: DATABASE_URL (por defecto, PostgreSQL local).
Las pruebas crean un schema desechable y cada prueba corre en una
transacción que se revierte al terminar.
"""
import os
import re
from pathlib import Path

import psycopg
import pytest

# Sube desde esta carpeta hasta encontrar los .sql (funciona sin importar la profundidad)
INV_DIR = next(d for d in Path(__file__).resolve().parents if (d / "tablas_item_182679.sql").exists())
SQL_FILES = ["tablas_item_182679.sql", "funciones_uom_182679.sql", "vistas_item_182679.sql"]
SCHEMA = "erp_test_182679"
DB_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/postgres")


@pytest.fixture(scope="session", autouse=True)
def schema():
    with psycopg.connect(DB_URL, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        c.execute(f"CREATE SCHEMA {SCHEMA}")
        c.execute(f"SET search_path TO {SCHEMA}")
        for name in SQL_FILES:
            texto = (INV_DIR / name).read_text(encoding="utf-8")
            try:
                c.execute(texto)
            except psycopg.Error as exc:
                declaradas = re.findall(r"CREATE TABLE(?: IF NOT EXISTS)?\s+(\w+)", texto, re.I)
                creadas = sorted(r[0] for r in c.execute(
                    "SELECT tablename FROM pg_tables WHERE schemaname = %s", (SCHEMA,)))
                raise RuntimeError(
                    f"Falló al cargar {INV_DIR / name}\n  Error: {exc}\n"
                    f"  Tablas que declara ese archivo: {declaradas}\n"
                    f"  Tablas existentes en {SCHEMA}: {creadas}\n"
                    "  Si 'existentes' trae uom_group/uom_conversion, en el repo quedó la versión "
                    "vieja de tablas_item_182679.sql (debe crear udm y udm_conversiones).") from exc
            tablas = sorted(r[0] for r in c.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = %s", (SCHEMA,)))
            print(f"[conftest] {name} cargado. Tablas: {tablas}")
    yield
    with psycopg.connect(DB_URL, autocommit=True) as c:
        c.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")


@pytest.fixture
def conn(schema):
    c = psycopg.connect(DB_URL, options=f"-c search_path={SCHEMA}")
    c.execute("SELECT 1")  # abre la transacción: conn.transaction() usará SAVEPOINT
    yield c
    c.rollback()
    c.close()


@pytest.fixture
def expect_pg_error(conn):
    """Ejecuta SQL que debe fallar; devuelve el error para inspeccionarlo."""
    def _run(sql, params=None, *, message=None, constraint=None):
        try:
            with conn.transaction():  # SAVEPOINT: la transacción de la prueba sigue viva
                conn.execute(sql, params)
        except psycopg.Error as exc:
            if message is not None:
                assert exc.diag.message_primary == message
            if constraint is not None:
                assert exc.diag.constraint_name == constraint
            return exc
        pytest.fail("Se esperaba un error de PostgreSQL y no ocurrió")
    return _run


@pytest.fixture
def make_group(conn):
    def _make(name="Piezas y cajas", base="PZA", extras=None):
        gid = conn.execute(
            "INSERT INTO udm (name, unidad_base) VALUES (%s, %s) RETURNING udm_id",
            (name, base),
        ).fetchone()[0]
        for code, factor in (extras or {}).items():
            conn.execute("INSERT INTO udm_conversiones VALUES (%s, %s, %s)", (gid, code, factor))
        return gid
    return _make


@pytest.fixture
def make_item(conn):
    def _make(codigo, group_id, **overrides):
        cols = {"codigo": codigo, "descripcion": f"Artículo {codigo}", "udm_id": group_id, **overrides}
        names = ", ".join(cols)
        marks = ", ".join(["%s"] * len(cols))
        conn.execute(f"INSERT INTO item ({names}) VALUES ({marks})", list(cols.values()))
        return codigo
    return _make


@pytest.fixture
def a1(make_group, make_item):
    """Artículo A1 con 1 CAJA = 50 PZA (y 1 DOCENA = 12 PZA)."""
    gid = make_group(extras={"CAJA": 50, "DOCENA": 12})
    make_item("A1", gid, es_de_venta=True, es_de_compra=True)
    return gid


@pytest.fixture
def lineas(conn):
    """Tabla inventory_doc_line mínima (la real vive en otro componente) con la guarda de UoM."""
    conn.execute(
        """CREATE TABLE inventory_doc_line (
             id BIGSERIAL PRIMARY KEY,
             item_code VARCHAR(50) NOT NULL REFERENCES item (codigo),
             uom_code  VARCHAR(10) NOT NULL,
             qty       NUMERIC(19,6) NOT NULL)"""
    )
    conn.execute("SELECT fn_attach_uom_guard('inventory_doc_line')")