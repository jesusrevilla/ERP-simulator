"""Agente de Detección de Cuellos de Botella en Rutas de Producción (175329).

Uso:
    python agente_cuellos_botella.py --modo neo4j      # grafo real en Neo4j (GitHub Actions)
    python agente_cuellos_botella.py --modo memoria    # sin Neo4j, mismo cálculo en Python

Flujo:
    1. Carga el escenario (rutas, centros de trabajo, órdenes) al grafo de conocimiento.
    2. Consulta con Cypher la carga por centro, las alternativas y la etapa limitante.
    3. En modo neo4j verifica que Cypher coincida con el cálculo de referencia.
    4. El sistema experto diagnostica (R01-R03, R08) y el planificador actúa (R04-R06, R07).
    5. Escribe las decisiones en el grafo y genera las evidencias (JSON + Markdown).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import calculo
from planificador import construir_estado, planear
from reglas import demanda_vs_limitante

BASE = Path(__file__).parent
ESCENARIO = BASE / "datos" / "escenario_rutas.json"
TOLERANCIA = 1e-6


# --------------------------------------------------------------------------
# Obtención de tablas
# --------------------------------------------------------------------------

def tablas_referencia(esc: dict) -> dict:
    return {
        "asignaciones": calculo.asignaciones(esc),
        "carga_por_centro": calculo.carga_por_centro(esc),
        "alternativas": calculo.alternativas(esc),
        "flujo_y_throughput": calculo.flujo_y_throughput(esc),
    }


def _normalizar(valor):
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return valor


def comparar(cypher: dict, referencia: dict) -> list[str]:
    """Regresa la lista de diferencias entre las tablas de Cypher y la referencia."""
    claves = {
        "asignaciones": ("folio", "secuencia"),
        "carga_por_centro": ("centro",),
        "alternativas": ("ruta", "secuencia", "centro_alterno"),
        "flujo_y_throughput": ("ruta",),
    }
    diferencias = []
    for tabla, clave in claves.items():
        a = {tuple(f[k] for k in clave): f for f in cypher[tabla]}
        b = {tuple(f[k] for k in clave): f for f in referencia[tabla]}
        if a.keys() != b.keys():
            diferencias.append(f"{tabla}: filas distintas {sorted(a.keys() ^ b.keys())}")
            continue
        for k in b:
            for campo, esperado in b[k].items():
                obtenido = a[k].get(campo)
                if isinstance(esperado, (int, float)) and isinstance(obtenido, (int, float)) \
                        and not isinstance(esperado, bool):
                    if abs(obtenido - esperado) > TOLERANCIA:
                        diferencias.append(f"{tabla}{k}.{campo}: Cypher={obtenido} referencia={esperado}")
                elif _normalizar(obtenido) != _normalizar(esperado):
                    diferencias.append(f"{tabla}{k}.{campo}: Cypher={obtenido} referencia={esperado}")
    return diferencias


# --------------------------------------------------------------------------
# Ejecución
# --------------------------------------------------------------------------

def ejecutar(modo: str, escenario: Path, salida: Path) -> dict:
    esc = calculo.cargar_escenario(escenario)
    periodo = esc["periodo"]
    referencia = tablas_referencia(esc)
    resultado = {
        "agente": "Agente de Detección de Cuellos de Botella en Rutas",
        "matricula": "175329",
        "modo": modo,
        "ejecutado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "periodo": periodo,
        "parametros": esc["parametros"],
    }

    driver = None
    if modo == "neo4j":
        import grafo
        driver = grafo.conectar()
        grafo.cargar_grafo(driver, esc)
        tablas = grafo.leer_tablas(driver, periodo["codigo"])
        resultado["grafo"] = grafo.contar_grafo(driver)
        diferencias = comparar(tablas, referencia)
        resultado["verificacion_cypher"] = {"coincide": not diferencias, "diferencias": diferencias}
    else:
        tablas = referencia

    resultado["tablas"] = tablas
    estado = construir_estado(periodo, esc["parametros"], tablas["carga_por_centro"],
                              tablas["asignaciones"], tablas["alternativas"])
    plan = planear(estado)
    plan["alertas_iniciales"] += demanda_vs_limitante(tablas["flujo_y_throughput"], tablas["asignaciones"])

    decisiones = plan["alertas_iniciales"] + plan["acciones"] + plan["alertas_finales"]
    for i, d in enumerate(decisiones, start=1):
        d["id"] = f"D-{i:02d}"
    resultado["plan"] = plan

    if driver is not None:
        resultado["decisiones_en_grafo"] = grafo.registrar_decisiones(driver, periodo["codigo"], decisiones)
        driver.close()

    salida.mkdir(parents=True, exist_ok=True)
    (salida / f"resultado_{modo}.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (salida / f"reporte_{modo}.md").write_text(reporte_markdown(resultado), encoding="utf-8")
    return resultado


# --------------------------------------------------------------------------
# Reporte
# --------------------------------------------------------------------------

def _pct(v):
    return "—" if v is None else f"{v:.1%}"


def reporte_markdown(r: dict) -> str:
    plan = r["plan"]
    final = {c["centro"]: c for c in plan["carga_final"]}
    l = [
        f"# Reporte del {r['agente']} ({r['matricula']})",
        "",
        f"- Modo de ejecución: **{r['modo']}**",
        f"- Ejecutado: {r['ejecutado_en']}",
        f"- Periodo: {r['periodo']['codigo']} ({r['periodo']['fecha_inicio']} a "
        f"{r['periodo']['fecha_fin']}, {r['periodo']['dias_habiles']} días hábiles)",
        f"- Umbrales: riesgo {r['parametros']['umbral_riesgo']:.0%}, cuello "
        f"{r['parametros']['umbral_cuello']:.0%}, aprobación automática hasta "
        f"${r['parametros']['umbral_aprobacion_mxn']} MXN",
        "",
    ]
    if "verificacion_cypher" in r:
        v = r["verificacion_cypher"]
        l += ["## Verificación de las consultas Cypher", "",
              "Las tablas de Cypher **coinciden** con el cálculo de referencia en Python."
              if v["coincide"] else "**Hay diferencias:**\n\n" + "\n".join(f"- {d}" for d in v["diferencias"]),
              ""]
        l += ["## Grafo cargado en Neo4j", "", "| Etiqueta | Nodos |", "|---|---|"]
        l += [f"| {n['etiqueta']} | {n['total']} |" for n in r["grafo"]["nodos"]]
        l += ["", "| Relación | Total |", "|---|---|"]
        l += [f"| {n['tipo']} | {n['total']} |" for n in r["grafo"]["relaciones"]]
        l.append("")

    l += ["## Carga por centro de trabajo", "",
          "| Centro | Nombre | Capacidad (min) | Carga inicial (min) | Utilización inicial | "
          "Carga final (min) | Utilización final |",
          "|---|---|---|---|---|---|---|"]
    for c in r["tablas"]["carga_por_centro"]:
        f = final[c["centro"]]
        activo = "" if c["activo"] else " (inactivo)"
        l.append(f"| {c['centro']} | {c['nombre']}{activo} | {c['capacidad_min']} | {c['carga_min']} | "
                 f"{_pct(c['utilizacion'])} | {f['carga_min']:g} | {_pct(f['utilizacion'])} |")

    l += ["", "## Etapa limitante por ruta (Teoría de Restricciones)", "",
          "| Ruta | Etapas | Flujo unitario (min) | Etapa limitante | Centro | Unidades máx. en el periodo |",
          "|---|---|---|---|---|---|"]
    for f in r["tablas"]["flujo_y_throughput"]:
        l.append(f"| {f['ruta']} | {' → '.join(f['secuencia_etapas'])} | {f['flujo_unitario_min']} | "
                 f"{f['etapa_limitante']} | {f['centro_limitante']} | {f['unidades_max_periodo']} |")

    l += ["", "## Alertas iniciales (diagnóstico)", "", "| ID | Regla | Severidad | Centro | Detalle |",
          "|---|---|---|---|---|"]
    l += [f"| {a['id']} | {a['regla']} | {a['severidad']} | {a['centro']} | {a['detalle']} |"
          for a in plan["alertas_iniciales"]]

    l += ["", "## Plan de acciones del agente", "",
          "| ID | Regla | Acción | Centro | Orden | Destino | Estado (R07) | Aprobador | Detalle |",
          "|---|---|---|---|---|---|---|---|---|"]
    for a in plan["acciones"]:
        l.append(f"| {a['id']} | {a['regla']} | {a['tipo']} | {a['centro']} | {a.get('folio') or '—'} | "
                 f"{a.get('centro_destino') or '—'} | {a['estado']} | {a.get('aprobador') or '—'} | {a['detalle']} |")

    l += ["", "## Traza del motor de inferencia", "", "| Ciclo | Agenda (regla@centro) | Elegida |",
          "|---|---|---|"]
    l += [f"| {t['ciclo']} | {', '.join(t['agenda'])} | {t['elegida']} |" for t in plan["traza"]]

    l += ["", "## Alertas finales (después del plan)", ""]
    if plan["alertas_finales"]:
        l += ["| ID | Regla | Severidad | Centro | Detalle |", "|---|---|---|---|---|"]
        l += [f"| {a['id']} | {a['regla']} | {a['severidad']} | {a['centro']} | {a['detalle']} |"
              for a in plan["alertas_finales"]]
    else:
        l.append("Sin alertas.")

    if "decisiones_en_grafo" in r:
        l += ["", "## Decisiones guardadas en Neo4j (consulta 09c)", "",
              f"Se crearon {len(r['decisiones_en_grafo'])} nodos `:Decision` ligados con "
              "`[:SOBRE]`, `[:AFECTA]` y `[:MUEVE_A]`.", "",
              "| ID | Regla | Tipo | Estado | Centro | Orden | Destino |", "|---|---|---|---|---|---|---|"]
        l += [f"| {d['id']} | {d['regla']} | {d['tipo']} | {d['estado']} | {d['centro']} | "
              f"{d['orden'] or '—'} | {d['destino'] or '—'} |" for d in r["decisiones_en_grafo"]]
    l.append("")
    return "\n".join(l)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modo", choices=["neo4j", "memoria"], default="neo4j")
    ap.add_argument("--escenario", type=Path, default=ESCENARIO)
    ap.add_argument("--salida", type=Path, default=BASE / "evidencias")
    args = ap.parse_args(argv)

    r = ejecutar(args.modo, args.escenario, args.salida)
    print(reporte_markdown(r))
    if not r.get("verificacion_cypher", {"coincide": True})["coincide"]:
        print("ERROR: las consultas Cypher no coinciden con el cálculo de referencia", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
