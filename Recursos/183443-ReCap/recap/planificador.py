"""Planificador de alternativas (R14, R15 y R16)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .reglas import carga_del_dia, evaluar_disponibilidad


@dataclass
class Alternativa:
    tipo: str  # "sustituto" o "horario"
    recurso: str
    inicio: datetime
    fin: datetime
    regla: str  # "R14" o "R15"


def buscar_alternativa(recurso, sustitutos, inicio, fin, carga, horizonte_dias=7):
   
    candidatos = [
        s for s in sustitutos
        if s.estado == "activo" and s.tipo == recurso.tipo and s.unidad_medida == recurso.unidad_medida
    ]
    candidatos.sort(key=lambda s: carga_del_dia(s, inicio.date()))  # menor carga primero
    for s in candidatos:
        if not evaluar_disponibilidad(s, inicio, fin, carga):
            return Alternativa("sustituto", s.codigo, inicio, fin, "R14")

    for dias in range(1, horizonte_dias + 1):
        delta = timedelta(days=dias)
        if not evaluar_disponibilidad(recurso, inicio + delta, fin + delta, carga):
            return Alternativa("horario", recurso.codigo, inicio + delta, fin + delta, "R15")
    return None
