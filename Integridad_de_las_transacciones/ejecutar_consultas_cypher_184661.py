"""
Ejecuta las consultas de un archivo .cypher contra Neo4j e imprime los resultados (184661).
Cada consulta termina en ';' y el comentario '// ...' anterior es su título.
"""

import os
import sys
import time


def leer_consultas(ruta):
    consultas, titulo, lineas = [], None, []
    with open(ruta, encoding="utf-8") as archivo:
        for linea in archivo:
            texto = linea.strip()
            if texto.startswith("//"):
                if not lineas:
                    titulo = texto.lstrip("/ ").strip()
                continue
            if texto:
                lineas.append(linea.rstrip())
            if texto.endswith(";"):
                consultas.append((titulo or f"Consulta {len(consultas) + 1}",
                                  "\n".join(lineas).rstrip(";")))
                titulo, lineas = None, []
    return consultas


def conectar():
    from neo4j import GraphDatabase

    uri = f"bolt://{os.getenv('NEO4J_HOST', 'localhost')}:{os.getenv('NEO4J_PORT', '7687')}"
    driver = GraphDatabase.driver(uri, auth=(os.getenv("NEO4J_USER", "neo4j"),
                                             os.getenv("NEO4J_PASSWORD", "password")))
    for intento in range(30):
        try:
            driver.verify_connectivity()
            return driver
        except Exception:
            time.sleep(3)
    raise SystemExit("No se pudo conectar a Neo4j")


def imprimir_tabla(filas):
    if not filas:
        print("  (sin resultados)")
        return
    columnas = list(filas[0].keys())
    anchos = [max(len(c), *(len(str(f[c])) for f in filas)) for c in columnas]
    print("  " + " | ".join(c.ljust(a) for c, a in zip(columnas, anchos)))
    print("  " + "-+-".join("-" * a for a in anchos))
    for f in filas:
        print("  " + " | ".join(str(f[c]).ljust(a) for c, a in zip(columnas, anchos)))


def main():
    consultas = leer_consultas(sys.argv[1])
    driver = conectar()
    try:
        for titulo, consulta in consultas:
            print(f"\n=== {titulo} ===")
            records, _, _ = driver.execute_query(consulta)
            imprimir_tabla([r.data() for r in records])
    finally:
        driver.close()


if __name__ == "__main__":
    main()
