"""Línea de comandos del ItemMaster Guardian (185348).

    python -m itemmaster_guardian demo
    python -m itemmaster_guardian movimiento SALIDA SKU CANTIDAD --origen ALM-PROD [--destino ...] [--ejecutar]
    python -m itemmaster_guardian orden COMPRA|PRODUCCION SKU CANTIDAD
    python -m itemmaster_guardian estado SKU NUEVO_ESTADO "motivo" [--sustituto SKU] [--aplicar-sustituto]
    python -m itemmaster_guardian bom PADRE COMPONENTE CANTIDAD
    python -m itemmaster_guardian proveedor SKU SUP-CODE LEAD_TIME MINIMO [--no-aprobado]
    python -m itemmaster_guardian optimizar [SKU ...]
    python -m itemmaster_guardian monitorear
    python -m itemmaster_guardian auditar
    python -m itemmaster_guardian reglas
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from .agent import ItemMasterGuardian
from .kb import BACKGROUND, RULES
from .repositories import EVIDENCE_DIR, AuditLog, PgRepository, json_default, make_neo4j


def dump(o) -> str:
    return json.dumps(o, indent=2, ensure_ascii=False, default=json_default)


def _reason(r: dict) -> str:
    m = r.get("motivos") or []
    return "; ".join(m).replace("|", "/") or "-"


def run_demo(g: ItemMasterGuardian) -> dict:
    report = {"generado": datetime.now(timezone.utc).isoformat(), "bitacora": g.audit.target}
    L = ["# Evidencia de ejecución - ItemMaster Guardian & Inventory Optimizer (185348)\n",
         f"- Fecha: {report['generado']}", f"- Bitácora de decisiones: {g.audit.target}",
         f"- Neo4j: {'sí' if g.neo4j else 'no (DFS sobre PostgreSQL)'}\n",
         "## Base de conocimiento\n",
         f"{len(BACKGROUND)} axiomas y {len(RULES)} reglas de acción:\n"]
    for name, sentence in BACKGROUND:
        L.append(f"- {name}")
    for r in RULES.values():
        L.append(f"- **{r.action}** ↔ " + " ∧ ".join(lbl for lbl, _ in r.conditions))

    L += ["\n## 1. Movimientos de almacén (BPMN: Fin Procesado / Fin Rechazado)\n",
          "| Movimiento | Decisión | Modelos revisados | Condición que no se cumple / resultado |", "|---|---|---|---|"]
    moves = [("SALIDA", "GPU-RTX", 3, "ALM-PROD", None), ("SALIDA", "PSU-650W", 1, "ALM-MP", None),
             ("SALIDA", "SSD-1TB-NVME", 50, "ALM-PROD", None), ("TRANSFERENCIA", "CPU-RYZEN-7", 10, "ALM-MP", "ALM-OLD"),
             ("TRANSFERENCIA", "CPU-RYZEN-7", 10, "ALM-MP", "ALM-PROD"), ("ENTRADA", "GPU-RTX-3060", 2, None, "ALM-CEDIS"),
             ("ENTRADA", "SSD-2TB-NVME", 3, None, "ALM-MP")]
    report["movimientos"] = []
    for tipo, sku, q, o, d in moves:
        r = g.validar_movimiento(tipo, sku, q, o, d, ejecutar=True)
        report["movimientos"].append(r)
        if r["decision"] == "RECHAZADO":
            res = _reason(r)
        else:
            parts = []
            if o:
                parts.append(f"{o}: {r['stock_origen_antes']:g} → {r['stock_origen_despues']:g}")
            if d:
                parts.append(f"{d}: → {r['stock_destino_despues']:g}")
            res = "; ".join(parts)
        L.append(f"| {tipo} {q} `{sku}` {o or ''}→{d or ''} | **{r['decision']}** ({r['fin']}) | "
                 f"{r.get('modelos_revisados', '-')} | {res}{' — ' + r['regla_bpmn'] if r.get('regla_bpmn') else ''} |")

    L += ["\n## 2. Órdenes de compra y producción\n",
          "| Orden | Decisión | Condición que no se cumple / detalle |", "|---|---|---|"]
    report["ordenes"] = []
    for tipo, sku, q in (("COMPRA", "GPU-RTX-3060", 5), ("COMPRA", "SSD-2TB-NVME", 10),
                         ("PRODUCCION", "PC-GAMING-01", 20), ("PRODUCCION", "PC-GAMING-PRO", 5)):
        r = g.validar_orden(tipo, sku, q)
        report["ordenes"].append(r)
        det = _reason(r)
        if r.get("faltantes"):
            det = "faltantes (explosión DFS): " + ", ".join(f"{f['sku']} {f['disponible']:g}/{f['requerido']:g}" for f in r["faltantes"])
        if r.get("componentes_no_activos"):
            det += "; componentes no activos: " + ", ".join(f"{c['sku']} ({c['estado']})" for c in r["componentes_no_activos"])
        L.append(f"| {tipo} {q} `{sku}` | **{r['decision']}** | {det} |")

    L += ["\n## 3. EVT-301 Vincular componentes a la BOM (DFS)\n",
          "| Liga | Decisión | Motivo |", "|---|---|---|"]
    report["bom"] = []
    for p, c, q in (("SUB-MB-PREP", "PC-GAMING-01", 1), ("PC-GAMING-01", "GPU-RTX-3060", 1),
                    ("PC-GAMING-PRO", "PASTA-TERM", 2)):
        r = g.vincular_bom(p, c, q)
        report["bom"].append(r)
        L.append(f"| `{p}` ← `{c}` × {q} | **{r['decision']}** | {'; '.join(r['motivos']) or 'BOMAttachedToItemEvent'} |")

    L += ["\n## 4. EVT-402 Ciclo de vida (model checking + DFS de dependencias)\n",
          "| Solicitud | Decisión | Detalle |", "|---|---|---|"]
    report["ciclo_vida"] = []
    for sku, new, why, sub, apply in (
            ("MB-B650", "Obsoleto", "Fin de vida del proveedor", None, False),
            ("PC-GAMING-PRO", "Activo", "Liberar modelo nuevo", None, False),
            ("PSU-650W", "Obsoleto", "Lote con falla de calidad", "PSU-750W", True),
            ("PC-GAMING-PRO", "Activo", "Liberar modelo nuevo", None, False),
            ("RAM-32GB-DDR5", "Obsoleto", "Sin demanda", None, False),
            ("GPU-RTX-3060", "Activo", "Reactivar", None, False)):
        r = g.cambiar_estado(sku, new, why, sub, apply)
        report["ciclo_vida"].append(r)
        det = r.get("escalamiento") or _reason(r)
        if r["decision"] == "APROBADO":
            det = r.get("evento", "")
            if r.get("boms_reemplazo"):
                det += f"; sustituto {sub} aplicado en {r['boms_reemplazo']}"
            if r.get("efecto"):
                det += f"; {r['efecto']}"
        elif r.get("componentes_no_activos"):
            det += "; " + ", ".join(f"{c['camino']} ({c['estado']})" for c in r["componentes_no_activos"])
        L.append(f"| `{sku}` {r['estado_actual']} → {new} | **{r['decision']}** | {det} |")

    L += ["\n## 5. Optimización de umbrales (Hill Climbing con lead time)\n",
          "| SKU | Lead time | Lote Q | ROP | EarlyWarning | Costo simulado | Fill rate | Iteraciones |",
          "|---|---|---|---|---|---|---|---|"]
    opt = g.optimizar_umbrales()
    report["optimizacion"] = opt
    for r in opt:
        if "rop_nuevo" in r:
            L.append(f"| `{r['sku']}` | {r['lead_time']} d | {r['lote_q']} | {r['rop_anterior']:g} → **{r['rop_nuevo']}** | "
                     f"{r['ewt_anterior']:g} → **{r['ewt_nuevo']}** | {r['costo_anterior']:,.0f} → {r['costo_nuevo']:,.0f} | "
                     f"{r['fill_rate_anterior']:.1%} → {r['fill_rate_nuevo']:.1%} | {r['iteraciones']} |")
        else:
            L.append(f"| `{r['sku']}` | - | - | - | - | {r['decision']}: {r['detalle']} | - | - |")

    L.append("\n### EVT-403 Cambio de proveedor: NVIDIA amplía el lead time de GPU-RTX de 21 a 28 días\n")
    sup = g.vincular_proveedor("GPU-RTX", "SUP-NVIDIA", 28, 5, True)
    report["proveedor"] = sup
    ro = sup["reoptimizacion"]
    L.append(f"ReorderPoint {ro['rop_anterior']:g} → **{ro['rop_nuevo']}**, EarlyWarningThreshold "
             f"{ro['ewt_anterior']:g} → **{ro['ewt_nuevo']}** (trayectoria: "
             + " → ".join(str(t["rop"]) for t in ro["trayectoria"]) + ")")

    L += ["\n## 6. Monitoreo de existencias\n", "| SKU | Alerta | Severidad | Acción sugerida |", "|---|---|---|---|"]
    mon = g.monitorear_stock()
    report["monitoreo"] = mon
    for a in mon:
        L.append(f"| `{a['sku']}` | {a['tipo']} | {a['severidad']} | {a['accion']} |")

    L.append("\n## 7. Auditoría de estructuras\n")
    aud = g.auditar_estructuras()
    report["auditoria"] = aud
    L.append(f"- Ciclos en la BOM: {aud['ciclos'] or 'ninguno'}")
    for e in aud["estructuras_con_componentes_bloqueados"]:
        L.append(f"- `{e['sku']}` ({e['estado']}) usa componentes no activos: "
                 + ", ".join(f"{c['sku']} ({c['estado']})" for c in e["componentes"]))
    L.append(f"- Artículos de compra activos sin proveedor aprobado: {aud['comprados_sin_proveedor'] or 'ninguno'}")
    if aud["verificacion_neo4j"]:
        for sku, chk in aud["verificacion_neo4j"].items():
            L.append(f"- Neo4j vs DFS `{sku}`: {'coinciden' if chk['coinciden'] else 'NO coinciden'} ({chk['cypher']})")

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "demo_185348.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (EVIDENCE_DIR / "demo_185348.json").write_text(dump(report), encoding="utf-8")
    print("\n".join(L))
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="itemmaster_guardian", description="ItemMaster Guardian & Inventory Optimizer (185348)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo"); sub.add_parser("monitorear"); sub.add_parser("auditar"); sub.add_parser("reglas")
    m = sub.add_parser("movimiento")
    m.add_argument("tipo", choices=["ENTRADA", "SALIDA", "TRANSFERENCIA"]); m.add_argument("sku")
    m.add_argument("cantidad", type=float); m.add_argument("--origen"); m.add_argument("--destino")
    m.add_argument("--ejecutar", action="store_true")
    o = sub.add_parser("orden"); o.add_argument("tipo", choices=["COMPRA", "PRODUCCION"]); o.add_argument("sku")
    o.add_argument("cantidad", type=float)
    e = sub.add_parser("estado"); e.add_argument("sku"); e.add_argument("nuevo"); e.add_argument("motivo")
    e.add_argument("--sustituto"); e.add_argument("--aplicar-sustituto", action="store_true")
    b = sub.add_parser("bom"); b.add_argument("padre"); b.add_argument("componente"); b.add_argument("cantidad", type=float)
    s = sub.add_parser("proveedor"); s.add_argument("sku"); s.add_argument("proveedor"); s.add_argument("lead_time", type=int)
    s.add_argument("minimo", type=float); s.add_argument("--no-aprobado", action="store_true")
    z = sub.add_parser("optimizar"); z.add_argument("skus", nargs="*")
    args = p.parse_args(argv)

    if args.cmd == "reglas":
        for name, sentence in BACKGROUND:
            print(f"{name}: {sentence}")
        for r in RULES.values():
            print(f"{r.action}: {r.sentence()}")
        return 0

    repo = PgRepository()
    neo = make_neo4j()
    try:
        g = ItemMasterGuardian(repo, AuditLog(), neo)
        if args.cmd == "demo":
            run_demo(g)
            return 0
        if args.cmd == "movimiento":
            r = g.validar_movimiento(args.tipo, args.sku, args.cantidad, args.origen, args.destino, args.ejecutar)
        elif args.cmd == "orden":
            r = g.validar_orden(args.tipo, args.sku, args.cantidad)
        elif args.cmd == "estado":
            r = g.cambiar_estado(args.sku, args.nuevo, args.motivo, args.sustituto, args.aplicar_sustituto)
        elif args.cmd == "bom":
            r = g.vincular_bom(args.padre, args.componente, args.cantidad)
        elif args.cmd == "proveedor":
            r = g.vincular_proveedor(args.sku, args.proveedor, args.lead_time, args.minimo, not args.no_aprobado)
        elif args.cmd == "optimizar":
            r = g.optimizar_umbrales(args.skus or None)
        elif args.cmd == "monitorear":
            r = g.monitorear_stock()
        else:
            r = g.auditar_estructuras()
        print(dump(r))
        return 2 if isinstance(r, dict) and r.get("decision", "").startswith("RECHAZ") else 0
    finally:
        repo.close()
        if neo:
            neo.close()


if __name__ == "__main__":
    sys.exit(main())
