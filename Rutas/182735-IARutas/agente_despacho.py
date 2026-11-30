"""RutaGuard: agente de cumplimiento y planeación de despacho de rutas.

Ciclo del agente: percibir (grafo de conocimiento) -> razonar (sistema experto)
-> planear (orden topológico de etapas) -> actuar (alertas, recomendaciones,
aprobaciones y escalamientos).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SEVERIDAD = {"CRITICA": 0, "ALTA": 1, "MEDIA": 2, "INFO": 3}
HECHOS = ("ordenes", "etapas", "precedencias", "lineas", "existencias")


# --- Consultas Cypher --------------------------------------------------------

def cargar_cypher(ruta: Path = AQUI / "cypher_despacho.cypher") -> dict[str, str]:
    """Lee las sentencias del archivo .cypher; cada una inicia con '// @nombre'."""
    sentencias: dict[str, list[str]] = {}
    actual = None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        marca = re.match(r"^//\s*@(\w+)\s*$", linea)
        if marca:
            actual = marca.group(1)
            sentencias[actual] = []
        elif actual is not None:
            sentencias[actual].append(linea)
    return {nombre: "\n".join(lineas).strip() for nombre, lineas in sentencias.items()}


# --- Base de hechos ------------------------------------------------------------

def construir_hechos(escenario: dict) -> dict[str, list[dict]]:
    """Convierte el escenario JSON en las mismas filas que devuelven las consultas Cypher."""
    hechos: dict[str, list[dict]] = {clave: [] for clave in HECHOS}
    for orden in escenario["ordenes"]:
        folio = orden["folio"]
        hechos["ordenes"].append({k: orden[k] for k in ("folio", "estatus", "cantidad", "fecha_inicio", "fecha_fin")})
        etapas = sorted(orden["etapas"], key=lambda e: e["secuencia"])
        for e in etapas:
            hechos["etapas"].append({"folio": folio, **e})
        for desde, hasta in zip(etapas, etapas[1:]):
            hechos["precedencias"].append({"folio": folio, "desde": desde["secuencia"], "hasta": hasta["secuencia"]})
        for n, linea in enumerate(orden["lineas"], start=1):
            hechos["lineas"].append({"id": f"{folio}-L{n}", "folio": folio, **linea})
    hechos["existencias"] = [dict(x) for x in escenario["existencias"]]
    return hechos


def normalizar(hechos: dict[str, list[dict]]) -> dict[str, list[str]]:
    return {k: sorted(json.dumps(fila, sort_keys=True) for fila in hechos[k]) for k in HECHOS}


def parametros_carga(hechos: dict[str, list[dict]]) -> dict[str, list[dict]]:
    return {
        "ordenes": hechos["ordenes"],
        "etapas": hechos["etapas"],
        "precedencias": [
            {"desde": f"{p['folio']}-{p['desde']}", "hasta": f"{p['folio']}-{p['hasta']}"}
            for p in hechos["precedencias"]
        ],
        "lineas": hechos["lineas"],
        "existencias": hechos["existencias"],
    }


class GrafoMemoria:
    def __init__(self, escenario: dict):
        self.escenario = escenario

    def hechos(self) -> dict[str, list[dict]]:
        return construir_hechos(self.escenario)


class GrafoNeo4j:
    def __init__(self, uri: str, usuario: str, clave: str):
        from neo4j import GraphDatabase

        self.driver = GraphDatabase.driver(uri, auth=(usuario, clave))
        self.cypher = cargar_cypher()

    def esperar(self, segundos: int = 120) -> None:
        limite = time.time() + segundos
        while True:
            try:
                self.driver.verify_connectivity()
                return
            except Exception:
                if time.time() > limite:
                    raise
                time.sleep(3)

    def cargar(self, escenario: dict) -> None:
        parametros = parametros_carga(construir_hechos(escenario))
        with self.driver.session() as sesion:
            sesion.run(self.cypher["carga_limpiar"])
            for nombre in ("ordenes", "etapas", "precedencias", "lineas", "existencias"):
                sesion.run(self.cypher[f"carga_{nombre}"], parametros)

    def hechos(self) -> dict[str, list[dict]]:
        with self.driver.session() as sesion:
            return {k: [r.data() for r in sesion.run(self.cypher[f"consulta_{k}"])] for k in HECHOS}

    def cerrar(self) -> None:
        self.driver.close()


# --- Planeación: grafo de precedencia de etapas -------------------------------

def orden_topologico(nodos: list[int], aristas: list[tuple[int, int]]) -> list[int]:
    entradas = {n: 0 for n in nodos}
    sucesores: dict[int, list[int]] = defaultdict(list)
    for a, b in aristas:
        if a in entradas and b in entradas:
            sucesores[a].append(b)
            entradas[b] += 1
    cola = deque(sorted(n for n, grado in entradas.items() if grado == 0))
    resultado = []
    while cola:
        n = cola.popleft()
        resultado.append(n)
        for m in sorted(sucesores[n]):
            entradas[m] -= 1
            if entradas[m] == 0:
                cola.append(m)
    if len(resultado) != len(nodos):
        raise ValueError("El grafo de etapas contiene un ciclo")
    return resultado


# --- Sistema experto -------------------------------------------------------------

@dataclass(frozen=True)
class Hallazgo:
    regla: str
    nodo: str
    orden: str
    severidad: str
    tipo: str
    mensaje: str
    responsable: str


class Contexto:
    def __init__(self, hechos: dict[str, list[dict]], fecha_corte: date):
        self.hechos = hechos
        self.fecha_corte = fecha_corte
        self.ordenes = {o["folio"]: o for o in hechos["ordenes"]}
        self.etapas: dict[str, list[dict]] = defaultdict(list)
        for e in sorted(hechos["etapas"], key=lambda e: (e["folio"], e["secuencia"])):
            self.etapas[e["folio"]].append(e)
        self.lineas: dict[str, list[dict]] = defaultdict(list)
        for l in sorted(hechos["lineas"], key=lambda l: (l["folio"], l["id"])):
            self.lineas[l["folio"]].append(l)
        self.existencias = {(x["almacen"], x["material"]): x["cantidad"] for x in hechos["existencias"]}

    def liberadas(self) -> list[str]:
        return [f for f, o in sorted(self.ordenes.items()) if o["estatus"] == "LIBERADA"]

    def secuencias(self, folio: str) -> list[int]:
        return [e["secuencia"] for e in self.etapas[folio]]

    def lineas_de(self, folio: str, secuencia: int) -> list[dict]:
        return [l for l in self.lineas[folio] if l["secuencia"] == secuencia]

    def pendientes(self, folio: str, secuencia: int) -> list[dict]:
        return [l for l in self.lineas_de(folio, secuencia) if l["despachada"] < l["planificada"]]


def _fecha(texto: str) -> date:
    return date.fromisoformat(texto)


def rg01_secuencia(c: Contexto) -> list[Hallazgo]:
    salida = []
    for folio in sorted(c.ordenes):
        secs = c.secuencias(folio)
        if secs and secs != list(range(1, len(secs) + 1)):
            salida.append(Hallazgo(
                "RG-01", "C1", folio, "CRITICA", "ESCALAMIENTO",
                f"La secuencia de etapas {secs} no es entera y correlativa desde 1; corregir la configuración de la ruta.",
                "Ingeniero de procesos"))
    return salida


def rg02_horizonte(c: Contexto) -> list[Hallazgo]:
    salida = []
    for folio, orden in sorted(c.ordenes.items()):
        for e in c.etapas[folio]:
            if _fecha(e["fecha_inicio"]) < _fecha(orden["fecha_inicio"]) or _fecha(e["fecha_fin"]) > _fecha(orden["fecha_fin"]):
                salida.append(Hallazgo(
                    "RG-02", "C2", folio, "ALTA", "ESCALAMIENTO",
                    f"La etapa {e['secuencia']} ({e['fecha_inicio']} a {e['fecha_fin']}) queda fuera del horizonte de la orden "
                    f"({orden['fecha_inicio']} a {orden['fecha_fin']}).",
                    "Planeador de producción"))
    return salida


def rg03_despacho_fuera_de_orden(c: Contexto) -> list[Hallazgo]:
    salida = []
    for folio in c.liberadas():
        for e in c.etapas[folio]:
            if not any(l["despachada"] > 0 for l in c.lineas_de(folio, e["secuencia"])):
                continue
            previa = next((p["secuencia"] for p in c.etapas[folio]
                           if p["secuencia"] < e["secuencia"] and c.pendientes(folio, p["secuencia"])), None)
            if previa is not None:
                salida.append(Hallazgo(
                    "RG-03", "C3", folio, "CRITICA", "ALERTA",
                    f"La etapa {e['secuencia']} tiene despachos, pero la etapa {previa} anterior no está completa; bloquear el avance.",
                    "Jefe de producción"))
    return salida


def rg04_faltante_de_stock(c: Contexto) -> list[Hallazgo]:
    salida = []
    stock = dict(c.existencias)
    for folio in c.liberadas():
        for e in c.etapas[folio]:
            for l in c.pendientes(folio, e["secuencia"]):
                clave = (e["almacen"], l["material"])
                falta = l["planificada"] - l["despachada"]
                tomado = min(stock.get(clave, 0), falta)
                stock[clave] = stock.get(clave, 0) - tomado
                falta -= tomado
                if falta <= 0:
                    continue
                alterno = next((alm for (alm, mat), cant in sorted(stock.items())
                                if mat == l["material"] and alm != e["almacen"] and cant >= falta), None)
                if alterno:
                    stock[(alterno, l["material"])] -= falta
                    salida.append(Hallazgo(
                        "RG-04", "E1b", folio, "ALTA", "RECOMENDACION",
                        f"Faltan {falta} de {l['material']} en {e['almacen']} para la etapa {e['secuencia']}; "
                        f"transferir {falta} desde {alterno}.",
                        "Almacén"))
                else:
                    salida.append(Hallazgo(
                        "RG-04", "E1b", folio, "CRITICA", "ESCALAMIENTO",
                        f"Faltan {falta} de {l['material']} para la etapa {e['secuencia']} y ningún almacén tiene existencia; solicitar compra.",
                        "Compras"))
    return salida


def rg05_lineas_huerfanas(c: Contexto) -> list[Hallazgo]:
    salida = []
    for folio in sorted(c.ordenes):
        validas = set(c.secuencias(folio))
        for l in c.lineas[folio]:
            if l["secuencia"] is None or l["secuencia"] not in validas:
                salida.append(Hallazgo(
                    "RG-05", "F1", folio, "ALTA", "ALERTA",
                    f"La línea de {l['material']} no pertenece a ninguna etapa de la orden; asignarla a una etapa.",
                    "Ingeniero de procesos"))
    return salida


def rg06_sobredespacho(c: Contexto) -> list[Hallazgo]:
    salida = []
    for folio in sorted(c.ordenes):
        for l in c.lineas[folio]:
            if l["despachada"] > l["planificada"]:
                salida.append(Hallazgo(
                    "RG-06", "E1b", folio, "CRITICA", "ALERTA",
                    f"Sobredespacho de {l['material']}: se despacharon {l['despachada']} y se planificaron {l['planificada']}.",
                    "Jefe de producción"))
    return salida


def rg07_atraso(c: Contexto) -> list[Hallazgo]:
    salida = []
    for folio in c.liberadas():
        orden = c.ordenes[folio]
        hay_pendientes = False
        for e in c.etapas[folio]:
            if not c.pendientes(folio, e["secuencia"]):
                continue
            hay_pendientes = True
            dias = (c.fecha_corte - _fecha(e["fecha_fin"])).days
            if dias > 0:
                salida.append(Hallazgo(
                    "RG-07", "B3", folio, "ALTA", "ALERTA",
                    f"La etapa {e['secuencia']} lleva {dias} día(s) de atraso respecto a la fecha de corte {c.fecha_corte}.",
                    "Planeador de producción"))
        if hay_pendientes and _fecha(orden["fecha_fin"]) < c.fecha_corte:
            salida.append(Hallazgo(
                "RG-07", "C2", folio, "CRITICA", "ESCALAMIENTO",
                f"La orden venció el {orden['fecha_fin']} y aún tiene despachos pendientes.",
                "Jefe de producción"))
    return salida


def rg08_aprobacion(c: Contexto, previos: list[Hallazgo]) -> list[Hallazgo]:
    salida = []
    for folio in c.liberadas():
        if any(h.orden == folio and h.severidad in ("CRITICA", "ALTA") for h in previos):
            continue
        etapas = c.etapas[folio]
        siguiente = next((e for e in etapas if c.pendientes(folio, e["secuencia"])), None)
        if siguiente:
            materiales = ", ".join(
                f"{l['planificada'] - l['despachada']} x {l['material']}" for l in c.pendientes(folio, siguiente["secuencia"]))
            salida.append(Hallazgo(
                "RG-08", "C3", folio, "INFO", "APROBACION",
                f"Aprobar el despacho de la etapa {siguiente['secuencia']} desde {siguiente['almacen']}: {materiales}.",
                "Planeador de producción"))
        elif etapas:
            planificado = sum(l["planificada"] * l["costo"] for l in c.lineas[folio])
            real = sum(l["despachada"] * l["costo"] for l in c.lineas[folio])
            salida.append(Hallazgo(
                "RG-08", "E1c", folio, "INFO", "APROBACION",
                f"Todas las etapas están despachadas; aprobar el cierre. Costo real {real} contra planificado {planificado}.",
                "Planeador de producción"))
    return salida


REGLAS = (rg01_secuencia, rg02_horizonte, rg03_despacho_fuera_de_orden, rg04_faltante_de_stock,
          rg05_lineas_huerfanas, rg06_sobredespacho, rg07_atraso)


# --- Agente ------------------------------------------------------------------------

def planificar(c: Contexto, folio: str) -> dict:
    orden = c.ordenes[folio]
    etapas = {e["secuencia"]: e for e in c.etapas[folio]}
    aristas = [(p["desde"], p["hasta"]) for p in c.hechos["precedencias"] if p["folio"] == folio]
    pasos = []
    for secuencia in orden_topologico(sorted(etapas), aristas):
        e = etapas[secuencia]
        pendientes = c.pendientes(folio, secuencia)
        pasos.append({
            "secuencia": secuencia, "codigo": e["codigo"], "almacen": e["almacen"],
            "fecha_inicio": e["fecha_inicio"], "fecha_fin": e["fecha_fin"],
            "estado": "PENDIENTE" if pendientes else "COMPLETA",
            "pendientes": [{"material": l["material"], "cantidad": l["planificada"] - l["despachada"]} for l in pendientes],
        })
    holgura = (_fecha(orden["fecha_fin"]) - _fecha(pasos[-1]["fecha_fin"])).days if pasos else None
    return {"orden": folio, "pasos": pasos, "holgura_dias": holgura}


@dataclass
class Informe:
    fecha_corte: str
    hallazgos: list[Hallazgo]
    planes: list[dict]

    def resumen(self) -> dict[str, dict[str, int]]:
        por_tipo: dict[str, int] = defaultdict(int)
        por_severidad: dict[str, int] = defaultdict(int)
        for h in self.hallazgos:
            por_tipo[h.tipo] += 1
            por_severidad[h.severidad] += 1
        return {"por_tipo": dict(sorted(por_tipo.items())),
                "por_severidad": dict(sorted(por_severidad.items(), key=lambda kv: SEVERIDAD[kv[0]]))}

    def a_dict(self) -> dict:
        return {"fecha_corte": self.fecha_corte, "resumen": self.resumen(),
                "hallazgos": [asdict(h) for h in self.hallazgos], "planes": self.planes}

    def a_markdown(self) -> str:
        r = self.resumen()
        lineas = ["# Informe RutaGuard", "", f"Fecha de corte: {self.fecha_corte}", "", "## Resumen", "",
                  "| Acción | Total |", "|---|---|"]
        lineas += [f"| {tipo} | {total} |" for tipo, total in r["por_tipo"].items()]
        lineas += ["", "| Severidad | Total |", "|---|---|"]
        lineas += [f"| {sev} | {total} |" for sev, total in r["por_severidad"].items()]
        lineas += ["", "## Hallazgos y acciones", "",
                   "| Orden | Regla | Nodo | Severidad | Acción | Responsable | Detalle |", "|---|---|---|---|---|---|---|"]
        lineas += [f"| {h.orden} | {h.regla} | {h.nodo} | {h.severidad} | {h.tipo} | {h.responsable} | {h.mensaje} |"
                   for h in self.hallazgos]
        lineas += ["", "## Plan de despacho", ""]
        for plan in self.planes:
            estado = "viable" if plan["viable"] else "no viable"
            lineas += [f"### {plan['orden']} ({estado}, holgura {plan['holgura_dias']} día(s))", "",
                       "| Etapa | Almacén | Fechas | Estado | Pendiente |", "|---|---|---|---|---|"]
            for p in plan["pasos"]:
                pendiente = ", ".join(f"{x['cantidad']} x {x['material']}" for x in p["pendientes"]) or "-"
                lineas.append(f"| {p['secuencia']} {p['codigo']} | {p['almacen']} | {p['fecha_inicio']} a {p['fecha_fin']} | {p['estado']} | {pendiente} |")
            lineas.append("")
        return "\n".join(lineas)


class Agente:
    def __init__(self, grafo):
        self.grafo = grafo

    def analizar(self, fecha_corte: date) -> Informe:
        contexto = Contexto(self.grafo.hechos(), fecha_corte)
        hallazgos: list[Hallazgo] = []
        for regla in REGLAS:
            hallazgos += regla(contexto)
        hallazgos += rg08_aprobacion(contexto, hallazgos)
        hallazgos.sort(key=lambda h: (SEVERIDAD[h.severidad], h.orden, h.regla, h.mensaje))
        planes = []
        for folio in contexto.liberadas():
            plan = planificar(contexto, folio)
            plan["viable"] = not any(h.orden == folio and h.severidad == "CRITICA" for h in hallazgos)
            planes.append(plan)
        return Informe(fecha_corte.isoformat(), hallazgos, planes)


# --- Línea de comandos -------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RutaGuard: agente de cumplimiento y planeación de despacho de rutas")
    ap.add_argument("--escenario", default=str(AQUI / "escenario_gaming_pc.json"))
    ap.add_argument("--backend", choices=("memoria", "neo4j"), default="memoria")
    ap.add_argument("--corte", help="fecha de corte AAAA-MM-DD (por defecto, la del escenario)")
    ap.add_argument("--paridad", action="store_true", help="con --backend neo4j, compara los hechos del grafo contra la memoria")
    ap.add_argument("--markdown", help="archivo de salida del informe en Markdown")
    ap.add_argument("--json", help="archivo de salida del informe en JSON")
    args = ap.parse_args(argv)

    escenario = json.loads(Path(args.escenario).read_text(encoding="utf-8"))
    corte = date.fromisoformat(args.corte or escenario["fecha_corte"])

    if args.backend == "memoria":
        grafo = GrafoMemoria(escenario)
    else:
        grafo = GrafoNeo4j(os.getenv("NEO4J_URI", "bolt://localhost:7687"),
                           os.getenv("NEO4J_USERNAME", "neo4j"), os.environ["NEO4J_PASSWORD"])
        grafo.esperar()
        grafo.cargar(escenario)
        if args.paridad:
            if normalizar(grafo.hechos()) != normalizar(construir_hechos(escenario)):
                print("Paridad FALLIDA: los hechos de Neo4j difieren de los de memoria", file=sys.stderr)
                return 1
            print("Paridad OK: los hechos de Neo4j coinciden con los de memoria")

    informe = Agente(grafo).analizar(corte)
    if args.backend == "neo4j":
        grafo.cerrar()
    texto = informe.a_markdown()
    print(texto)
    if args.markdown:
        Path(args.markdown).write_text(texto, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(informe.a_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
