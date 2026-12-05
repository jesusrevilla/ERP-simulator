import os
from neo4j import GraphDatabase
import psycopg
from psycopg.rows import dict_row


PG_QUERY_ARTICULOS = """
SELECT sku, descripcion, tipo_item, uom_base_id, es_discreto, costo_estandar, activo
FROM articulos;
"""

PG_QUERY_BOMS = """
SELECT
    bom_id,
    parent_sku,
    version_codigo,
    cantidad_base,
    uom_id,
    estado,
    fecha_inicio,
    fecha_fin
FROM bom_cabecera;
"""

PG_QUERY_LINEAS = """
SELECT
    bd.bom_id,
    bc.parent_sku,
    bc.version_codigo,
    bc.estado,
    bd.component_sku,
    bd.cantidad,
    bd.uom_id,
    bd.scrap_merma
FROM bom_detalle bd
JOIN bom_cabecera bc ON bc.bom_id = bd.bom_id;
"""

CYPHER_SYNC_ARTICULOS = """
UNWIND $articulos AS row
MERGE (a:Articulo {sku: row.sku})
SET a.descripcion = row.descripcion,
    a.tipo_item = row.tipo_item,
    a.uom_base_id = row.uom_base_id,
    a.es_discreto = row.es_discreto,
    a.costo_estandar = toFloat(row.costo_estandar),
    a.activo = row.activo
FOREACH (_ IN CASE WHEN row.tipo_item = 'PT' THEN [1] ELSE [] END | SET a:ProductoTerminado)
FOREACH (_ IN CASE WHEN row.tipo_item = 'SE' THEN [1] ELSE [] END | SET a:Subensamble)
FOREACH (_ IN CASE WHEN row.tipo_item = 'MP' THEN [1] ELSE [] END | SET a:MateriaPrima);
"""

CYPHER_SYNC_BOMS = """
UNWIND $boms AS bom
MATCH (p:Articulo {sku: bom.parent_sku})
MERGE (v:VersionBOM {bom_id: bom.bom_id})
SET v.version_codigo = bom.version_codigo,
    v.estado = bom.estado,
    v.cantidad_base = toFloat(bom.cantidad_base),
    v.uom_id = bom.uom_id,
    v.fecha_inicio = CASE WHEN bom.fecha_inicio IS NOT NULL THEN datetime(bom.fecha_inicio) ELSE NULL END,
    v.fecha_fin = CASE WHEN bom.fecha_fin IS NOT NULL THEN datetime(bom.fecha_fin) ELSE NULL END
MERGE (p)-[tv:TIENE_VERSION]->(v)
SET tv.estado = bom.estado,
    tv.version_codigo = bom.version_codigo;
"""

CYPHER_SYNC_LINEAS = """
UNWIND $lineas AS lin
MATCH (padre:Articulo {sku: lin.parent_sku})
MATCH (comp:Articulo {sku: lin.component_sku})
MERGE (padre)-[rel:ENSAMBLA_CON {bom_id: lin.bom_id, componente_sku: lin.component_sku}]->(comp)
SET rel.cantidad = toFloat(lin.cantidad),
    rel.scrap_merma = toFloat(lin.scrap_merma),
    rel.uom = lin.uom_id,
    rel.version = lin.version_codigo,
    rel.estado_bom = lin.estado;
"""

CYPHER_CHECK_CYCLES = """
MATCH p = (a:Articulo)-[:ENSAMBLA_CON*1..20]->(a)
RETURN [n IN nodes(p) | n.sku] AS ruta_ciclo;
"""


def fetch_postgres_data(pg_dsn: str):
    with psycopg.connect(pg_dsn, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(PG_QUERY_ARTICULOS)
            articulos = cur.fetchall()

            cur.execute(PG_QUERY_BOMS)
            boms_raw = cur.fetchall()
            boms = [
                {
                    **row,
                    "fecha_inicio": row["fecha_inicio"].isoformat() if row["fecha_inicio"] else None,
                    "fecha_fin": row["fecha_fin"].isoformat() if row["fecha_fin"] else None,
                }
                for row in boms_raw
            ]

            cur.execute(PG_QUERY_LINEAS)
            lineas = cur.fetchall()
    return articulos, boms, lineas


def sync_to_neo4j(uri: str, user: str, password: str, database: str, articulos, boms, lineas):
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        driver.execute_query(
            "CREATE CONSTRAINT art_sku_unique IF NOT EXISTS FOR (a:Articulo) REQUIRE a.sku IS UNIQUE",
            database_=database,
        )
        driver.execute_query(
            "CREATE CONSTRAINT ver_bom_id_unique IF NOT EXISTS FOR (v:VersionBOM) REQUIRE v.bom_id IS UNIQUE",
            database_=database,
        )
        driver.execute_query(CYPHER_SYNC_ARTICULOS, articulos=articulos, database_=database)
        driver.execute_query(CYPHER_SYNC_BOMS, boms=boms, database_=database)
        driver.execute_query(CYPHER_SYNC_LINEAS, lineas=lineas, database_=database)

        ciclos, _, _ = driver.execute_query(CYPHER_CHECK_CYCLES, database_=database)
        if ciclos:
            raise RuntimeError(f"Se detectaron ciclos en el grafo sincronizado: {[c.data() for c in ciclos]}")
    finally:
        driver.close()


def main():
    pg_dsn = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/erp_bom")
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USERNAME", "neo4j")
    neo4j_password = os.getenv("NEO4J_PASSWORD")
    neo4j_database = os.getenv("NEO4J_DATABASE", "neo4j")

    if not neo4j_password:
        raise ValueError("Define NEO4J_PASSWORD en el entorno antes de sincronizar.")

    articulos, boms, lineas = fetch_postgres_data(pg_dsn)
    sync_to_neo4j(neo4j_uri, neo4j_user, neo4j_password, neo4j_database, articulos, boms, lineas)
    print(f"Sincronización completada: {len(articulos)} artículos, {len(boms)} BOMs, {len(lineas)} líneas.")


if __name__ == "__main__":
    main()
