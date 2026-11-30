"""Modelos de datos que usa el motor de reglas (sin dependencias de base de datos)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional


@dataclass(frozen=True)
class Hallazgo:
    regla: str
    mensaje: str


@dataclass
class Turno:
    dia_semana: int  # 1 = lunes ... 7 = domingo
    hora_inicio: time
    hora_fin: time


@dataclass
class Calendario:
    nombre: str
    turnos: list = field(default_factory=list)  # list[Turno]
    dias_no_laborales: set = field(default_factory=set)  # set[date]


@dataclass
class Capacidad:
    capacidad_diaria: float
    unidades_simultaneas: int
    rendimiento: float = 1.0


@dataclass
class Intervalo:
    inicio: datetime
    fin: datetime
    carga: float = 0.0


@dataclass
class Recurso:
    codigo: str
    nombre: str
    tipo: str
    unidad_medida: str
    estado: str = "activo"
    calendario: Optional[Calendario] = None
    capacidad: Optional[Capacidad] = None
    mantenimientos: list = field(default_factory=list)  # list[Intervalo]
    asignaciones: list = field(default_factory=list)  # list[Intervalo] (solo aprobadas)
