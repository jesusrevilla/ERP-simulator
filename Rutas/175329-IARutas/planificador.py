"""Planificador del agente: motor de inferencia con encadenamiento hacia adelante.

Ciclo reconocer-actuar:
  1. Construir la agenda con todas las activaciones de las reglas de acción.
  2. Resolver el conflicto: primero el centro más saturado y, para ese centro,
     la regla de mayor saliencia (R04 > R05 > R06); después el desempate de la regla.
  3. Ejecutar la acción sobre el estado (simulación), aplicar R07 y repetir
     hasta que no queden cuellos de botella sin atender.
"""
from __future__ import annotations

import copy

from reglas import Estado, diagnosticar, regla_aprobacion, reglas_de_accion

MAX_CICLOS = 50


def construir_estado(periodo, parametros, carga_centros, asignaciones, alternativas) -> Estado:
    centros = {
        c["centro"]: {
            "nombre": c["nombre"],
            "activo": c["activo"],
            "costo_hora": c["costo_hora"],
            "capacidad_min": c["capacidad_min"],
        }
        for c in carga_centros
    }
    alts: dict[tuple[str, int], list[dict]] = {}
    for a in alternativas:
        alts.setdefault((a["ruta"], a["secuencia"]), []).append(a)
    return Estado(periodo=periodo, parametros=parametros, centros=centros,
                  asignaciones=copy.deepcopy(asignaciones), alternativas=alts)


def resumen_centros(estado: Estado) -> list[dict]:
    filas = []
    for codigo, c in estado.centros.items():
        util = estado.utilizacion(codigo)
        filas.append({
            "centro": codigo, "capacidad_min": c["capacidad_min"],
            "carga_min": round(estado.carga(codigo), 2),
            "utilizacion": None if util is None else round(util, 4),
        })
    return filas


def planear(estado: Estado) -> dict:
    """Ejecuta el diagnóstico, el ciclo de planeación y el diagnóstico final."""
    inicial = resumen_centros(estado)
    alertas_iniciales = diagnosticar(estado, "inicial")
    reglas = reglas_de_accion()
    acciones, traza = [], []

    for ciclo in range(1, MAX_CICLOS + 1):
        agenda = [act for regla in reglas for act in regla.activaciones(estado)]
        if not agenda:
            break
        elegida = max(agenda, key=lambda a: (a.utilizacion, a.regla.saliencia, a.desempate))
        traza.append({
            "ciclo": ciclo,
            "agenda": [f"{a.regla.id}@{a.centro}" for a in agenda],
            "elegida": f"{elegida.regla.id}@{elegida.centro}",
        })
        decision = elegida.regla.ejecutar(estado, elegida)
        acciones.append(regla_aprobacion(decision, estado.parametros))
    else:
        raise RuntimeError("El planificador no convergió")

    return {
        "carga_inicial": inicial,
        "alertas_iniciales": alertas_iniciales,
        "acciones": acciones,
        "traza": traza,
        "carga_final": resumen_centros(estado),
        "alertas_finales": diagnosticar(estado, "final"),
        "ordenes_reprogramadas": list(estado.reprogramadas),
    }
