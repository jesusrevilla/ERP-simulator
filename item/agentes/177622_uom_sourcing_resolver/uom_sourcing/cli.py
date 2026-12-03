"""Linea de comandos del agente.

Ejemplos:
  python -m uom_sourcing.cli run --source json
  python -m uom_sourcing.cli run --source neo4j --seed --write-back
  python -m uom_sourcing.cli convert --item RAM-DDR5-16 --qty 3 --from TARIMA --to PZA
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .agent import AgentReport, UomSourcingAgent
from .repository import JsonRepository, Neo4jRepository

BASE = Path(__file__).resolve().parent.parent
DEFAULT_DATA = BASE / "data" / "seed.json"


def render_markdown(rep: AgentReport, source: str) -> str:
    d = rep.to_dict()
    out = [
        "# Reporte de ejecucion - Agente 5: UoM & Sourcing Parameter Resolver",
        "",
        f"- **Run ID:** `{rep.run_id}`",
        f"- **Fuente de datos:** {source}",
        f"- **Metodo de conversion:** {rep.method.upper()}",
        f"- **Autor:** Francisco Javier Cruz Juarez (177622)",
        "",
        "## Resumen de acciones",
        "",
        "| Tipo | Cantidad |",
        "|---|---|",
    ]
    out += [f"| {k} | {v} |" for k, v in sorted(d["resumen_acciones"].items())]

    out += ["", "## Equivalencias rechazadas por reglas de integridad", ""]
    if d["equivalencias_rechazadas"]:
        out += ["| De | A | Scope | Motivo |", "|---|---|---|---|"]
        out += [f"| {r['de']} | {r['a']} | {r['scope']} | {r['motivo']} |" for r in d["equivalencias_rechazadas"]]
    else:
        out.append("Ninguna.")

    out += ["", "## Solicitudes de conversion", "",
            "| ID | Articulo | Cantidad | Resultado | Ruta | Exacta | Estado / Motivo |",
            "|---|---|---|---|---|---|---|"]
    for c in d["conversiones"]:
        if c["status"] == "OK":
            extra = "OK" + (" — " + "; ".join(c["advertencias"]) if c["advertencias"] else "")
            out.append(
                f"| {c['id']} | {c['item']} | {c['cantidad']} {c['de']} | {c['resultado']} {c['a']} | "
                f"{c['ruta']} | {'Si' if c['exacta'] else 'No'} | {extra} |"
            )
        else:
            out.append(f"| {c['id']} | {c['item']} | {c['cantidad']} {c['de']} | — | — | — | BLOQUEADO: {c['motivo']} |")

    out += ["", "## Comparacion BFS vs A*", "",
            "| ID | BFS ruta | BFS exacta | BFS resultado | A* ruta | A* exacta | A* resultado |",
            "|---|---|---|---|---|---|---|"]
    for a in d["comparacion_bfs_vs_astar"]:
        out.append(
            f"| {a['id']} | {a['bfs_ruta'] or '—'} | {a['bfs_exacta']} | {a['bfs_resultado'] or '—'} | "
            f"{a['astar_ruta'] or '—'} | {a['astar_exacta']} | {a['astar_resultado'] or '—'} |"
        )

    out += ["", "## Seleccion de proveedor (MRV + Greedy Best-First)", "", "```"]
    out += d["traza_mrv"]
    out += ["```", "",
            "| Paso | Articulo | Requerido | Dominio | Proveedor | Pedido | Recibe | Sobrecompra | h | Estado |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for s in d["abastecimiento"]:
        e = s["elegido"]
        if e:
            out.append(
                f"| {s['paso_mrv']} | {s['articulo']} | {s['requerido']} {s['unidad_inventario']} | {s['tamano_dominio']} | "
                f"{e['proveedor']} {'(pref.)' if e['preferente'] else ''} | {e['cantidad_a_pedir']} {e['unidad_compra']} | "
                f"{e['recibido_en_unidad_inventario']} | {e['sobrecompra_pct']}% | {e['h']} | {s['estado']} |"
            )
        else:
            out.append(
                f"| {s['paso_mrv']} | {s['articulo']} | {s['requerido']} {s['unidad_inventario']} | 0 | — | — | — | — | — | {s['estado']} |"
            )

    out += ["", "## Acciones del agente", "", "| Tipo | Severidad | Mensaje |", "|---|---|---|"]
    out += [f"| {a['type']} | {a['severity']} | {a['message']} |" for a in d["acciones"]]
    return "\n".join(out) + "\n"


def print_console(rep: AgentReport) -> None:
    d = rep.to_dict()
    print("=" * 78)
    print(" AGENTE 5 - UoM & Sourcing Parameter Resolver | 177622")
    print(f" Run: {rep.run_id} | metodo conversion: {rep.method.upper()}")
    print("=" * 78)
    print("\n[1] Conversiones")
    for c in d["conversiones"]:
        if c["status"] == "OK":
            print(f"  {c['id']} {c['cantidad']} {c['de']} -> {c['resultado']} {c['a']}  via {c['ruta']}"
                  f"  exacta={c['exacta']} {('! ' + '; '.join(c['advertencias'])) if c['advertencias'] else ''}")
        else:
            print(f"  {c['id']} BLOQUEADO -> {c['motivo']}")
    print("\n[2] Traza MRV + Greedy")
    for t in d["traza_mrv"]:
        print("  " + t)
    print("\n[3] Acciones")
    for a in d["acciones"]:
        print(f"  [{a['type']:<22}] ({a['severity']:<5}) {a['message']}")
    print("\nResumen:", d["resumen_acciones"])


def cmd_run(args) -> int:
    neo = None
    if args.source == "neo4j":
        neo = Neo4jRepository(args.uri, args.user, args.password, args.database)
        if args.seed:
            if args.reset:
                neo.reset()
            counts = neo.seed(JsonRepository(args.data).raw())
            print(f"Grafo cargado en Neo4j: {counts}")
        dataset = neo.load()
        source = f"Neo4j ({args.uri})"
    else:
        dataset = JsonRepository(args.data).load()
        source = f"JSON ({Path(args.data).name})"

    agent = UomSourcingAgent(dataset, method=args.method)
    rep = agent.run()
    print_console(rep)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    suffix = f"_{args.source}"
    (out / f"reporte{suffix}.json").write_text(
        json.dumps(rep.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out / f"reporte{suffix}.md").write_text(render_markdown(rep, source), encoding="utf-8")
    print(f"\nReportes escritos en {out}/reporte{suffix}.json y .md")

    if neo is not None:
        if args.write_back:
            neo.write_results(rep.run_id, rep.actions, rep.recommendations)
            print(f"Decisiones escritas en el grafo con runId={rep.run_id}")
        neo.close()

    if args.fail_on_escalation and any(a["type"] == "ESCALAMIENTO" for a in rep.actions):
        return 2
    return 0


def cmd_convert(args) -> int:
    dataset = JsonRepository(args.data).load()
    agent = UomSourcingAgent(dataset, method=args.method)
    res = agent.convert(args.item, args.qty, args.from_uom, args.to_uom)
    print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
    return 0 if res.ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="uom_sourcing", description="Agente 5 - UoM & Sourcing Parameter Resolver")
    sub = p.add_subparsers(dest="cmd", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data", default=str(DEFAULT_DATA), help="Archivo semilla JSON")
    common.add_argument("--method", choices=["astar", "bfs"], default="astar")

    r = sub.add_parser("run", parents=[common], help="Ejecuta el ciclo completo del agente")
    r.add_argument("--source", choices=["json", "neo4j"], default="json")
    r.add_argument("--uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"))
    r.add_argument("--user", default=os.getenv("NEO4J_USER", "neo4j"))
    r.add_argument("--password", default=os.getenv("NEO4J_PASSWORD", "password"))
    r.add_argument("--database", default=os.getenv("NEO4J_DATABASE"))
    r.add_argument("--seed", action="store_true", help="Carga data/seed.json en Neo4j antes de ejecutar")
    r.add_argument("--reset", action="store_true", help="Borra el grafo antes de cargar (solo con --seed)")
    r.add_argument("--write-back", action="store_true", help="Escribe decisiones en Neo4j")
    r.add_argument("--out", default=str(BASE / "evidencias"))
    r.add_argument("--fail-on-escalation", action="store_true")
    r.set_defaults(func=cmd_run)

    c = sub.add_parser("convert", parents=[common], help="Convierte una cantidad entre unidades")
    c.add_argument("--item", required=True)
    c.add_argument("--qty", required=True)
    c.add_argument("--from", dest="from_uom", required=True)
    c.add_argument("--to", dest="to_uom", required=True)
    c.set_defaults(func=cmd_convert)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
