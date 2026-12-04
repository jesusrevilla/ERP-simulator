"""Sincroniza el control de cambios (ECO) de hojas de ruta de PostgreSQL a Neo4j.

Lee las versiones, operaciones, ECO y ordenes de PostgreSQL, ejecuta
eco_rutas_grafo.cypher sentencia por sentencia (restricciones, carga y
consultas) e imprime el resultado de las consultas para los agentes.

Variables de entorno:
  PostgreSQL: PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE
  Neo4j:      NEO4J_URI (bolt://localhost:7687), NEO4J_USER, NEO4J_PASSWORD

Matricula: 184219
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from neo4j import GraphDatabase

ARCHIVO_CYPHER = Path(__file__).with_name("eco_rutas_grafo.cypher")

CONSULTAS_SQL = {
    "versiones": """
        SELECT hoja_ruta_id, numero, version, estatus,
               vigente_desde::TEXT AS vigente_desde, vigente_hasta::TEXT AS vigente_hasta,
               tiempo_total_min::FLOAT AS tiempo_total_min, hoja_origen_id
        FROM hoja_ruta
    """,
    "operaciones": """
        SELECT o.hoja_ruta_id, o.secuencia, e.codigo AS etapa, e.descripcion AS etapa_descripcion,
               c.codigo AS centro,
               (o.tiempo_preparacion_min + o.tiempo_ejecucion_min)::FLOAT AS tiempo_min,
               fn_eco_costo_estandar(o.tiempo_preparacion_min, o.tiempo_ejecucion_min,
                                     c.costo_hora)::FLOAT AS costo
        FROM hoja_ruta_operacion o
        JOIN etapa_ruta e     USING (etapa_ruta_id)
        JOIN centro_trabajo c USING (centro_trabajo_id)
    """,
    "ecos": """
        SELECT folio, hoja_ruta_id, hoja_ruta_nueva_id, tipo_cambio, origen, prioridad, estatus,
               fecha_efectividad::TEXT AS fecha_efectividad, motivo,
               fn_eco_delta_tiempo(eco_id)::FLOAT AS delta_min
        FROM eco_solicitud
    """,
    "detalles": """
        SELECT s.folio, e.codigo AS etapa, d.accion, d.justificacion,
               (CASE d.accion
                    WHEN 'AGREGAR'  THEN COALESCE(d.tiempo_preparacion_min, 0) + d.tiempo_ejecucion_min
                    WHEN 'ELIMINAR' THEN -(o.tiempo_preparacion_min + o.tiempo_ejecucion_min)
                    ELSE COALESCE(d.tiempo_preparacion_min, o.tiempo_preparacion_min)
                       + COALESCE(d.tiempo_ejecucion_min, o.tiempo_ejecucion_min)
                       - (o.tiempo_preparacion_min + o.tiempo_ejecucion_min)
                END)::FLOAT AS delta_min
        FROM eco_detalle d
        JOIN eco_solicitud s USING (eco_id)
        JOIN etapa_ruta e    USING (etapa_ruta_id)
        LEFT JOIN hoja_ruta_operacion o
               ON o.hoja_ruta_id = s.hoja_ruta_id AND o.etapa_ruta_id = d.etapa_ruta_id
    """,
    "ordenes": """
        SELECT folio, estatus, fecha_inicio::TEXT AS fecha_inicio, cantidad::FLOAT AS cantidad,
               hoja_ruta_id
        FROM orden_produccion
    """,
}

PARAMETROS_CONSULTA = {
    "numero": "RUTA-GAMING-PC",
    "folio": "ECO-2026-001",
    "fecha": "2026-12-20",
}


def leer_postgres() -> dict[str, list[dict]]:
    with psycopg.connect(row_factory=dict_row) as conn:
        return {nombre: conn.execute(sql).fetchall() for nombre, sql in CONSULTAS_SQL.items()}


def sentencias_cypher(texto: str) -> list[tuple[str, str]]:
    """Separa el archivo en (titulo, sentencia); el titulo es el comentario '// Qn ...'."""
    resultado = []
    for bloque in texto.split(";"):
        lineas = [l for l in bloque.strip().splitlines()]
        codigo = "\n".join(l for l in lineas if not l.strip().startswith("//")).strip()
        if not codigo:
            continue
        titulo = next((l.strip("/ ").strip() for l in lineas if l.strip().startswith("// Q")), "")
        resultado.append((titulo, codigo))
    return resultado


def imprimir_tabla(filas: list[dict]) -> None:
    if not filas:
        print("  (sin filas)")
        return
    columnas = list(filas[0].keys())
    texto = [[str(f[c]) for c in columnas] for f in filas]
    anchos = [max(len(c), *(len(t[i]) for t in texto)) for i, c in enumerate(columnas)]
    print("  " + " | ".join(c.ljust(a) for c, a in zip(columnas, anchos)))
    print("  " + "-+-".join("-" * a for a in anchos))
    for t in texto:
        print("  " + " | ".join(v.ljust(a) for v, a in zip(t, anchos)))


def main() -> int:
    datos = leer_postgres()
    print("PostgreSQL:", ", ".join(f"{k}={len(v)}" for k, v in datos.items()))

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    auth = (os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "password"))
    parametros = {**datos, **PARAMETROS_CONSULTA}

    with GraphDatabase.driver(uri, auth=auth, notifications_min_severity="OFF") as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            for titulo, sentencia in sentencias_cypher(ARCHIVO_CYPHER.read_text(encoding="utf-8")):
                filas = session.run(sentencia, parametros).data()
                if titulo:
                    print(f"\n{titulo}")
                    imprimir_tabla(filas)

            # Validacion: el grafo refleja exactamente lo que hay en PostgreSQL
            conteo = session.run("""
                RETURN COUNT { (:RutaVersion) }        AS versiones,
                       COUNT { ()-[:INCLUYE]->() }     AS operaciones,
                       COUNT { (:ECO) }                AS ecos,
                       COUNT { ()-[:CAMBIA]->() }      AS detalles,
                       COUNT { (:OrdenProduccion) }    AS ordenes
            """).single().data()

    esperado = {k: len(v) for k, v in datos.items()}
    print("\nNeo4j:", ", ".join(f"{k}={v}" for k, v in conteo.items()))
    if conteo != esperado:
        print(f"FALLO: el grafo no coincide con PostgreSQL {esperado}")
        return 1
    print("OK  el grafo coincide con PostgreSQL")
    return 0


if __name__ == "__main__":
    sys.exit(main())
