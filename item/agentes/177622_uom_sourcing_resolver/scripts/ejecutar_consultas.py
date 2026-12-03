"""Ejecuta cypher/03_consultas.cypher contra Neo4j y guarda los resultados como evidencia.

Uso:
  NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=password \
  python scripts/ejecutar_consultas.py [--out evidencias/consultas_neo4j.md]
"""

import argparse
import os
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def parse_queries(text: str) -> list[tuple[str, str]]:
    """Devuelve [(titulo, consulta)] a partir de bloques '// Qn. ...' terminados en ';'."""
    queries = []
    for block in re.split(r";[ \t]*$", text, flags=re.MULTILINE):
        lines = [l for l in block.strip().splitlines()]
        title = next((l[2:].strip() for l in lines if re.match(r"//\s*Q\d+", l)), None)
        body = "\n".join(l for l in lines if not l.strip().startswith("//")).strip()
        if title and body:
            queries.append((title, body))
    return queries


def to_md_table(rows: list[dict]) -> str:
    if not rows:
        return "_Sin resultados_\n"
    cols = list(rows[0].keys())
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join(str(r[c]).replace("|", "\\|") for c in cols) + " |")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(BASE / "cypher" / "03_consultas.cypher"))
    ap.add_argument("--out", default=str(BASE / "evidencias" / "consultas_neo4j.md"))
    args = ap.parse_args()

    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "password")),
    )
    md = ["# Evidencia: consultas Cypher ejecutadas en Neo4j", ""]
    failures = 0
    for title, q in parse_queries(Path(args.file).read_text(encoding="utf-8")):
        print(f"> {title}")
        md += [f"## {title}", "", "```cypher", q, "```", ""]
        try:
            records, _, _ = driver.execute_query(q)
            rows = [r.data() for r in records]
            md.append(to_md_table(rows))
            print(f"  {len(rows)} filas")
        except Exception as exc:  # noqa: BLE001 - se reporta en la evidencia
            failures += 1
            md.append(f"**Error:** `{exc}`\n")
            print(f"  ERROR: {exc}")
    driver.close()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(md), encoding="utf-8")
    print(f"Evidencia escrita en {args.out}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
