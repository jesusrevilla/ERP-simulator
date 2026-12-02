"""Planificador determinista de Lead Time por dependencias y disponibilidad.

No se conecta al ERP. Los datos de ejemplo deben marcarse como simulados.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Mapping, Optional, Tuple


@dataclass(frozen=True)
class Operation:
    code: str
    duration_hours: float
    predecessors: Tuple[str, ...] = ()
    materials: Tuple[str, ...] = ()
    resource: str = "default"


@dataclass(frozen=True)
class ScheduledOperation:
    code: str
    start: datetime
    end: datetime
    wait_material_hours: float
    wait_predecessor_hours: float
    resource: str


@dataclass
class Plan:
    operations: Dict[str, ScheduledOperation]
    critical_path: List[str]
    blocked_materials: Dict[str, List[str]] = field(default_factory=dict)

    @property
    def start(self) -> datetime:
        return min(op.start for op in self.operations.values())

    @property
    def end(self) -> datetime:
        return max(op.end for op in self.operations.values())

    @property
    def lead_time_hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600

    def kpis(self) -> Dict[str, float]:
        total = len(self.operations)
        wait_material = sum(op.wait_material_hours for op in self.operations.values())
        return {
            "lead_time_hours": self.lead_time_hours,
            "wait_material_hours": wait_material,
            "availability_by_operation_pct": 100.0 * (total - len(self.blocked_materials)) / total,
            "dependency_compliance_pct": 100.0,
        }


def _topological_order(operations: Mapping[str, Operation]) -> List[str]:
    indegree = {code: 0 for code in operations}
    children = {code: [] for code in operations}
    for op in operations.values():
        for parent in op.predecessors:
            if parent not in operations:
                raise ValueError(f"Predecesora inexistente: {parent} -> {op.code}")
            indegree[op.code] += 1
            children[parent].append(op.code)
    queue = [code for code, degree in indegree.items() if degree == 0]
    order = []
    while queue:
        code = queue.pop(0)
        order.append(code)
        for child in children[code]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if len(order) != len(operations):
        raise ValueError("Las dependencias contienen un ciclo")
    return order


def schedule(
    operations: Iterable[Operation],
    material_available_at: Mapping[str, datetime],
    start_at: datetime,
) -> Plan:
    """Calendariza operaciones usando una sola capacidad por recurso.

    La disponibilidad de cada material es una fecha absoluta. Un material
    ausente se reporta como bloqueado y evita producir un calendario parcial.
    """
    ops = {op.code: op for op in operations}
    if not ops:
        raise ValueError("Se requiere al menos una operación")
    if start_at.tzinfo is None:
        raise ValueError("start_at debe incluir zona horaria")
    for op in ops.values():
        if op.duration_hours <= 0:
            raise ValueError(f"Duración no positiva: {op.code}")
    order = _topological_order(ops)
    result: Dict[str, ScheduledOperation] = {}
    resource_end: Dict[str, datetime] = {}
    blocked: Dict[str, List[str]] = {}
    for code in order:
        op = ops[code]
        predecessor_end = max((result[p].end for p in op.predecessors), default=start_at)
        resource_ready = resource_end.get(op.resource, start_at)
        material_times = [material_available_at.get(m) for m in op.materials]
        missing = [m for m, t in zip(op.materials, material_times) if t is None]
        if missing:
            blocked[code] = missing
            continue
        material_ready = max(material_times, default=start_at)
        base_ready = max(start_at, predecessor_end, resource_ready)
        actual_start = max(base_ready, material_ready)
        wait_pred = max(0.0, (predecessor_end - base_ready).total_seconds() / 3600)
        wait_material = max(0.0, (material_ready - base_ready).total_seconds() / 3600)
        actual_end = actual_start + timedelta(hours=op.duration_hours)
        result[code] = ScheduledOperation(code, actual_start, actual_end, wait_material, wait_pred, op.resource)
        resource_end[op.resource] = actual_end
    if blocked:
        raise ValueError(f"Materiales sin fecha de disponibilidad: {blocked}")
    critical = []
    current = max(result.values(), key=lambda item: item.end)
    while True:
        critical.append(current.code)
        parents = [result[p] for p in ops[current.code].predecessors]
        if not parents:
            break
        current = max(parents, key=lambda item: item.end)
    critical.reverse()
    return Plan(result, critical)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

