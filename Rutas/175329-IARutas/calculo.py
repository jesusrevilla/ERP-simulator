"""Cálculo de referencia en Python a partir del escenario JSON.

Produce exactamente las mismas tablas que las consultas Cypher 04 a 07.
Sirve para dos cosas:
  1. Ejecutar el agente sin Neo4j (modo ``memoria``).
  2. Validar en GitHub Actions que los resultados de Cypher son correctos
     (prueba de integración: Cypher == referencia).
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

ESTATUS_ACTIVOS = ("LIBERADA", "PLANIFICADA")


def cargar_escenario(ruta: str | Path) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def capacidad_min(centro: dict, periodo: dict) -> int:
    """Minutos disponibles del centro en el periodo (0 si está inactivo)."""
    if not centro["activo"]:
        return 0
    return centro["capacidad_horas_dia"] * 60 * periodo["dias_habiles"] - centro["mantenimiento_min"]


def _en_periodo(orden: dict, periodo: dict) -> bool:
    ini, fin = date.fromisoformat(orden["fecha_inicio"]), date.fromisoformat(orden["fecha_fin"])
    p_ini, p_fin = date.fromisoformat(periodo["fecha_inicio"]), date.fromisoformat(periodo["fecha_fin"])
    return orden["estatus"] in ESTATUS_ACTIVOS and ini <= p_fin and fin >= p_ini


def asignaciones(esc: dict) -> list[dict]:
    """Equivalente a cypher/04_asignaciones.cypher."""
    rutas = {r["numero"]: r for r in esc["hojas_ruta"]}
    filas = []
    for od in esc["ordenes_produccion"]:
        if not _en_periodo(od, esc["periodo"]):
            continue
        for op in rutas[od["ruta"]]["operaciones"]:
            filas.append({
                "folio": od["folio"],
                "prioridad": od["prioridad"],
                "fecha_fin": od["fecha_fin"],
                "cantidad": od["cantidad"],
                "ruta": od["ruta"],
                "secuencia": op["secuencia"],
                "etapa": op["etapa"],
                "centro": op["centro"],
                "preparacion_min": op["preparacion_min"],
                "ejecucion_min": op["ejecucion_min"],
                "minutos": op["preparacion_min"] + op["ejecucion_min"] * od["cantidad"],
            })
    return sorted(filas, key=lambda f: (f["folio"], f["secuencia"]))


def carga_por_centro(esc: dict) -> list[dict]:
    """Equivalente a cypher/05_carga_por_centro.cypher."""
    filas_asig = asignaciones(esc)
    filas = []
    for c in esc["centros_trabajo"]:
        propias = [a for a in filas_asig if a["centro"] == c["codigo"]]
        cap = capacidad_min(c, esc["periodo"])
        carga = sum(a["minutos"] for a in propias)
        filas.append({
            "centro": c["codigo"],
            "nombre": c["nombre"],
            "activo": c["activo"],
            "costo_hora": c["costo_hora"],
            "capacidad_min": cap,
            "carga_min": carga,
            "operaciones": len(propias),
            "utilizacion": round(carga / cap, 4) if cap > 0 else None,
        })
    return sorted(filas, key=lambda f: (f["utilizacion"] is None, -(f["utilizacion"] or 0)))


def alternativas(esc: dict) -> list[dict]:
    """Equivalente a cypher/06_alternativas.cypher."""
    activos = {c["codigo"]: c["activo"] for c in esc["centros_trabajo"]}
    filas = []
    for r in esc["hojas_ruta"]:
        for op in r["operaciones"]:
            for alt in op["alternativas"]:
                filas.append({
                    "ruta": r["numero"],
                    "secuencia": op["secuencia"],
                    "centro_principal": op["centro"],
                    "centro_alterno": alt["centro"],
                    "factor_tiempo": alt["factor_tiempo"],
                    "alterno_activo": activos[alt["centro"]],
                })
    return sorted(filas, key=lambda f: (f["ruta"], f["secuencia"], f["centro_alterno"]))


def flujo_y_throughput(esc: dict) -> list[dict]:
    """Equivalente a cypher/07_flujo_y_throughput.cypher."""
    centros = {c["codigo"]: c for c in esc["centros_trabajo"]}
    filas = []
    for r in esc["hojas_ruta"]:
        ops = sorted(r["operaciones"], key=lambda o: o["secuencia"])
        limites = []
        for op in ops:
            cap = capacidad_min(centros[op["centro"]], esc["periodo"])
            unidades = 0 if cap <= op["preparacion_min"] else math.floor(
                (cap - op["preparacion_min"]) / op["ejecucion_min"])
            limites.append({"etapa": op["etapa"], "centro": op["centro"], "unidades_max": unidades})
        limite = min(limites, key=lambda l: l["unidades_max"])
        filas.append({
            "ruta": r["numero"],
            "secuencia_etapas": [o["etapa"] for o in ops],
            "flujo_unitario_min": sum(o["ejecucion_min"] for o in ops),
            "etapa_limitante": limite["etapa"],
            "centro_limitante": limite["centro"],
            "unidades_max_periodo": limite["unidades_max"],
        })
    return sorted(filas, key=lambda f: f["ruta"])
