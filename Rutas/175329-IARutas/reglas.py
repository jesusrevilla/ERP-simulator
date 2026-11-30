"""Sistema experto del Agente de Cuellos de Botella en Rutas (175329).

Base de conocimiento: reglas de producción SI <condición> ENTONCES <acción>.
Base de hechos: el ``Estado`` de planta (centros, capacidades y asignaciones
orden x operación) que se obtiene del grafo Neo4j.

Reglas de diagnóstico (no cambian el estado):
  R01  Cuello de botella:      utilización >= umbral_cuello (100 %)
  R02  Riesgo de saturación:   umbral_riesgo (85 %) <= utilización < 100 %
  R03  Centro inactivo con carga asignada
  R08  Demanda de la ruta mayor que la capacidad de su etapa limitante (TOC)

Reglas de acción (las usa el planificador, ordenadas por saliencia):
  R04  Reasignar operación a un centro alterno activo con holgura  (saliencia 30)
  R05  Reprogramar una orden con holgura al siguiente periodo      (saliencia 20)
  R06  Escalar al jefe de producción cuando no hay otra salida     (saliencia 10)

Regla de gobierno:
  R07  Aprobación automática o manual según impacto en costo y prioridad
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


# --------------------------------------------------------------------------
# Base de hechos
# --------------------------------------------------------------------------

@dataclass
class Estado:
    periodo: dict
    parametros: dict
    centros: dict[str, dict]                      # codigo -> datos (capacidad_min, costo_hora, activo, nombre)
    asignaciones: list[dict]                      # filas de 04_asignaciones
    alternativas: dict[tuple[str, int], list[dict]]
    escalados: set[str] = field(default_factory=set)
    reprogramadas: list[str] = field(default_factory=list)

    def carga(self, centro: str) -> float:
        return sum(a["minutos"] for a in self.asignaciones if a["centro"] == centro)

    def utilizacion(self, centro: str) -> float | None:
        cap = self.centros[centro]["capacidad_min"]
        return self.carga(centro) / cap if cap > 0 else None

    def excedente(self, centro: str) -> float:
        return max(0.0, self.carga(centro) - self.centros[centro]["capacidad_min"])

    def es_cuello(self, centro: str) -> bool:
        cap = self.centros[centro]["capacidad_min"]
        if cap <= 0:
            return False
        return self.carga(centro) / cap >= self.parametros["umbral_cuello"]

    def cuellos(self) -> list[str]:
        return [c for c in self.centros if self.es_cuello(c) and c not in self.escalados]

    def tiene_holgura(self, asignacion: dict) -> bool:
        return date.fromisoformat(asignacion["fecha_fin"]) > date.fromisoformat(self.periodo["fecha_fin"])


@dataclass
class Activacion:
    regla: "Regla"
    centro: str
    utilizacion: float
    desempate: tuple
    datos: dict


class Regla:
    id = ""
    nombre = ""
    saliencia = 0

    def activaciones(self, estado: Estado) -> list[Activacion]:
        raise NotImplementedError

    def ejecutar(self, estado: Estado, act: Activacion) -> dict:
        raise NotImplementedError


def _orden_candidatas(filas: list[dict], excedente: float, minutos_clave: str = "minutos") -> tuple:
    """Desempate común: menor prioridad primero (número más alto); luego la
    carga más chica que cubra el excedente; si ninguna lo cubre, la más grande."""
    def clave(f):
        m = f[minutos_clave]
        cubre = m >= excedente
        return (f["prioridad"], 1 if cubre else 0, -m if cubre else m)
    return clave


# --------------------------------------------------------------------------
# Reglas de diagnóstico
# --------------------------------------------------------------------------

def diagnosticar(estado: Estado, momento: str) -> list[dict]:
    """Aplica R01, R02 y R03 sobre el estado y regresa las alertas."""
    p = estado.parametros
    alertas = []
    for codigo, c in estado.centros.items():
        carga = estado.carga(codigo)
        util = estado.utilizacion(codigo)
        if util is None:
            if carga > 0:
                alertas.append(_alerta("R03", "CRITICA", codigo, momento,
                                       f"{codigo} está inactivo y tiene {carga:.0f} min asignados", util, carga, c))
            continue
        if util >= p["umbral_cuello"]:
            alertas.append(_alerta("R01", "CRITICA", codigo, momento,
                                   f"Cuello de botella: {codigo} al {util:.1%} "
                                   f"({carga:.0f} de {c['capacidad_min']:.0f} min)", util, carga, c))
        elif util >= p["umbral_riesgo"]:
            alertas.append(_alerta("R02", "MEDIA", codigo, momento,
                                   f"Riesgo de saturación: {codigo} al {util:.1%}", util, carga, c))
    return alertas


def _alerta(regla, severidad, centro, momento, detalle, util, carga, c):
    return {
        "regla": regla, "tipo": "ALERTA", "severidad": severidad, "estado": "INFORMADA",
        "momento": momento, "centro": centro, "folio": None, "centro_destino": None,
        "utilizacion": None if util is None else round(util, 4),
        "carga_min": carga, "capacidad_min": c["capacidad_min"], "detalle": detalle,
    }


def demanda_vs_limitante(flujo: list[dict], asignaciones: list[dict]) -> list[dict]:
    """R08: unidades pedidas por ruta contra la capacidad de su etapa limitante (TOC)."""
    pedidas: dict[str, int] = {}
    vistos = set()
    for a in asignaciones:
        if a["folio"] not in vistos:
            vistos.add(a["folio"])
            pedidas[a["ruta"]] = pedidas.get(a["ruta"], 0) + a["cantidad"]
    alertas = []
    for f in flujo:
        pedido = pedidas.get(f["ruta"], 0)
        if pedido > f["unidades_max_periodo"]:
            alertas.append({
                "regla": "R08", "tipo": "ALERTA", "severidad": "ALTA", "estado": "INFORMADA",
                "momento": "inicial", "centro": f["centro_limitante"], "folio": None, "centro_destino": None,
                "detalle": (f"{f['ruta']}: se piden {pedido} unidades y su etapa limitante "
                            f"{f['etapa_limitante']} ({f['centro_limitante']}) solo permite "
                            f"{f['unidades_max_periodo']} en el periodo"),
            })
    return alertas


# --------------------------------------------------------------------------
# Reglas de acción
# --------------------------------------------------------------------------

class R04Reasignar(Regla):
    id, nombre, saliencia = "R04", "Reasignar a centro alterno", 30

    def activaciones(self, estado):
        acts = []
        umbral = estado.parametros["umbral_riesgo"]
        for centro in estado.cuellos():
            exced = estado.excedente(centro)
            candidatas = []
            for a in estado.asignaciones:
                if a["centro"] != centro or a.get("reasignada"):
                    continue
                for alt in estado.alternativas.get((a["ruta"], a["secuencia"]), []):
                    destino = estado.centros.get(alt["centro_alterno"])
                    if not destino or not destino["activo"] or destino["capacidad_min"] <= 0:
                        continue
                    minutos_alt = a["preparacion_min"] + a["ejecucion_min"] * a["cantidad"] * alt["factor_tiempo"]
                    nueva_util = (estado.carga(alt["centro_alterno"]) + minutos_alt) / destino["capacidad_min"]
                    if nueva_util <= umbral:
                        candidatas.append({**a, "destino": alt["centro_alterno"],
                                           "factor_tiempo": alt["factor_tiempo"],
                                           "minutos_alt": minutos_alt, "nueva_util_destino": nueva_util})
            if candidatas:
                mejor = max(candidatas, key=_orden_candidatas(candidatas, exced))
                acts.append(Activacion(self, centro, estado.utilizacion(centro),
                                       _orden_candidatas(candidatas, exced)(mejor), mejor))
        return acts

    def ejecutar(self, estado, act):
        d = act.datos
        origen = estado.centros[act.centro]
        destino = estado.centros[d["destino"]]
        costo_antes = d["minutos"] / 60 * origen["costo_hora"]
        costo_despues = d["minutos_alt"] / 60 * destino["costo_hora"]
        util_antes = estado.utilizacion(act.centro)
        for a in estado.asignaciones:
            if a["folio"] == d["folio"] and a["secuencia"] == d["secuencia"]:
                a["centro"] = d["destino"]
                a["minutos"] = d["minutos_alt"]
                a["reasignada"] = True
        return {
            "regla": self.id, "tipo": "REASIGNACION", "centro": act.centro,
            "folio": d["folio"], "centro_destino": d["destino"], "etapa": d["etapa"],
            "minutos_movidos": round(d["minutos_alt"], 2), "prioridad": d["prioridad"],
            "delta_costo_mxn": round(costo_despues - costo_antes, 2),
            "utilizacion_antes": round(util_antes, 4),
            "utilizacion_despues": round(estado.utilizacion(act.centro), 4),
            "utilizacion_destino": round(estado.utilizacion(d["destino"]), 4),
            "detalle": (f"Mover {d['etapa']} de {d['folio']} de {act.centro} a {d['destino']} "
                        f"(factor de tiempo {d['factor_tiempo']}); {act.centro} pasa de "
                        f"{util_antes:.1%} a {estado.utilizacion(act.centro):.1%}"),
        }


class R05Reprogramar(Regla):
    id, nombre, saliencia = "R05", "Reprogramar orden con holgura", 20

    def activaciones(self, estado):
        acts = []
        minima = estado.parametros["prioridad_minima_reprogramable"]
        for centro in estado.cuellos():
            exced = estado.excedente(centro)
            candidatas = [a for a in estado.asignaciones
                          if a["centro"] == centro and a["prioridad"] >= minima and estado.tiene_holgura(a)]
            if candidatas:
                mejor = max(candidatas, key=_orden_candidatas(candidatas, exced))
                acts.append(Activacion(self, centro, estado.utilizacion(centro),
                                       _orden_candidatas(candidatas, exced)(mejor), mejor))
        return acts

    def ejecutar(self, estado, act):
        d = act.datos
        util_antes = estado.utilizacion(act.centro)
        liberados = {}
        for a in estado.asignaciones:
            if a["folio"] == d["folio"]:
                liberados[a["centro"]] = liberados.get(a["centro"], 0) + a["minutos"]
        estado.asignaciones = [a for a in estado.asignaciones if a["folio"] != d["folio"]]
        estado.reprogramadas.append(d["folio"])
        return {
            "regla": self.id, "tipo": "REPROGRAMACION", "centro": act.centro,
            "folio": d["folio"], "centro_destino": None, "prioridad": d["prioridad"],
            "minutos_liberados": {k: round(v, 2) for k, v in liberados.items()},
            "utilizacion_antes": round(util_antes, 4),
            "utilizacion_despues": round(estado.utilizacion(act.centro), 4),
            "detalle": (f"Reprogramar {d['folio']} (prioridad {d['prioridad']}, entrega {d['fecha_fin']}) "
                        f"al siguiente periodo; {act.centro} pasa de {util_antes:.1%} a "
                        f"{estado.utilizacion(act.centro):.1%}"),
        }


class R06Escalar(Regla):
    id, nombre, saliencia = "R06", "Escalar al jefe de producción", 10

    def __init__(self, reglas_previas: list[Regla]):
        self.previas = reglas_previas

    def activaciones(self, estado):
        con_salida = {act.centro for r in self.previas for act in r.activaciones(estado)}
        return [Activacion(self, c, estado.utilizacion(c), (0,), {})
                for c in estado.cuellos() if c not in con_salida]

    def ejecutar(self, estado, act):
        c = estado.centros[act.centro]
        exced = estado.excedente(act.centro)
        horas = exced / 60
        costo = horas * c["costo_hora"] * estado.parametros["costo_hora_extra_factor"]
        estado.escalados.add(act.centro)
        ordenes = sorted({a["folio"] for a in estado.asignaciones if a["centro"] == act.centro})
        return {
            "regla": self.id, "tipo": "ESCALAMIENTO", "centro": act.centro, "folio": None,
            "centro_destino": None, "excedente_min": round(exced, 2),
            "horas_extra": round(horas, 2), "costo_horas_extra_mxn": round(costo, 2),
            "ordenes_afectadas": ordenes,
            "utilizacion_antes": round(act.utilizacion, 4), "utilizacion_despues": round(act.utilizacion, 4),
            "detalle": (f"{act.centro} sigue al {act.utilizacion:.1%} sin alterno activo ni órdenes "
                        f"reprogramables: se requieren {horas:.2f} h extra "
                        f"(≈ ${costo:,.2f} MXN) o subcontratar. Órdenes: {', '.join(ordenes)}"),
        }


def regla_aprobacion(decision: dict, parametros: dict) -> dict:
    """R07: decide si la acción se aprueba sola o necesita a una persona."""
    tipo = decision["tipo"]
    if tipo == "REASIGNACION":
        if decision["delta_costo_mxn"] <= parametros["umbral_aprobacion_mxn"]:
            estado, rol = "APROBADA_AUTOMATICA", None
        else:
            estado, rol = "REQUIERE_APROBACION", "JEFE_PRODUCCION"
        severidad = "ALTA"
    elif tipo == "REPROGRAMACION":
        if decision["prioridad"] >= 3:
            estado, rol = "APROBADA_AUTOMATICA", None
        else:
            estado, rol = "REQUIERE_APROBACION", "PLANEADOR_PRODUCCION"
        severidad = "ALTA"
    else:  # ESCALAMIENTO
        estado, rol, severidad = "ESCALADA", "JEFE_PRODUCCION", "CRITICA"
    return {**decision, "estado": estado, "aprobador": rol, "severidad": severidad}


def reglas_de_accion() -> list[Regla]:
    r04, r05 = R04Reasignar(), R05Reprogramar()
    return [r04, r05, R06Escalar([r04, r05])]
