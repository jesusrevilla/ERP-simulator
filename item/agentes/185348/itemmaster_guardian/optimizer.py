"""Búsqueda local: Hill Climbing con restricciones de lead time para el punto de reorden.

Para cada artículo se reproduce día a día su consumo histórico (últimos N días)
con una política (s, Q): cuando la posición de inventario cae a s = ReorderPoint
se pide Q, que llega LeadTimeDays después (lead time del proveedor aprobado).

    costo(s) = costo de mantener + penalización por faltante + costo de pedir

Hill Climbing (descenso más pronunciado) parte del punto de reorden actual y
evalúa los vecinos s ± paso dentro del dominio factible
[SafetyStock, SafetyStock + 2 · demanda máxima durante el lead time]; se mueve al mejor
vecino mientras mejore el costo.

El umbral de alerta temprana se deriva del resultado:
    EarlyWarningThreshold = s + demanda promedio × ceil(LeadTime / 2)
para avisar con medio lead time de anticipación antes de tocar el punto de reorden.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

HOLDING_RATE = 0.25        # costo anual de mantener inventario (% del costo)
STOCKOUT_FACTOR = 0.50     # penalización por unidad faltante (% del costo)
ORDER_COST = 500.0         # costo fijo por pedido (MXN)


@dataclass
class SimResult:
    reorder_point: int
    cost: float
    holding: float
    shortage_units: float
    orders: int
    fill_rate: float


@dataclass
class ClimbResult:
    start: SimResult
    best: SimResult
    order_qty: int
    lead_time: int
    domain: tuple[int, int]
    early_warning: int
    trajectory: list[dict] = field(default_factory=list)

    @property
    def iterations(self) -> int:
        return len(self.trajectory) - 1


def order_quantity(daily_demand: list[float], unit_cost: float, min_order_qty: float) -> int:
    """Lote económico (EOQ) redondeado, nunca menor al mínimo del proveedor."""
    annual = sum(daily_demand) / max(len(daily_demand), 1) * 365
    holding = max(unit_cost * HOLDING_RATE, 0.01)
    eoq = math.sqrt(2 * annual * ORDER_COST / holding) if annual > 0 else 0
    return max(int(math.ceil(min_order_qty)), int(round(eoq)), 1)


def simulate(demand: list[float], reorder_point: int, order_qty: int, lead_time: int, unit_cost: float) -> SimResult:
    """Reproduce la demanda dos veces (la primera es calentamiento) y mide la segunda."""
    h = unit_cost * HOLDING_RATE / 365
    penalty = unit_cost * STOCKOUT_FACTOR
    on_hand = float(reorder_point + order_qty)
    pipeline: list[tuple[int, float]] = []
    holding = shortage = 0.0
    orders = 0
    total = 0.0
    horizon = len(demand)
    for t in range(2 * horizon):
        measuring = t >= horizon
        arrived = sum(q for day, q in pipeline if day == t)
        pipeline = [(day, q) for day, q in pipeline if day != t]
        on_hand += arrived
        d = demand[t % horizon]
        served = min(on_hand, d)
        on_hand -= served
        if measuring:
            shortage += d - served
            total += d
            holding += on_hand * h
        position = on_hand + sum(q for _, q in pipeline)
        if position <= reorder_point:
            pipeline.append((t + lead_time, float(order_qty)))
            if measuring:
                orders += 1
    cost = holding + shortage * penalty + orders * ORDER_COST
    fill = 1 - shortage / total if total else 1.0
    return SimResult(reorder_point, round(cost, 2), round(holding, 2), shortage, orders, round(fill, 4))


def hill_climb(demand: list[float], current_rop: float, safety_stock: float, lead_time: int,
               unit_cost: float, min_order_qty: float, max_iterations: int = 200) -> ClimbResult:
    q = order_quantity(demand, unit_cost, min_order_qty)
    mean = sum(demand) / len(demand) if demand else 0
    window = [sum(demand[i:i + lead_time]) for i in range(max(len(demand) - lead_time + 1, 1))]
    max_lt_demand = max(window) if window else 0
    lo = int(math.ceil(safety_stock))
    hi = int(lo + math.ceil(2 * max_lt_demand)) or lo + 1
    step = max(1, int(round(mean * lead_time / 4)))

    def evaluate(s: int) -> SimResult:
        return simulate(demand, s, q, lead_time, unit_cost)

    current = evaluate(min(max(int(round(current_rop)), lo), hi))
    start = current
    trajectory = [{"iteracion": 0, "rop": current.reorder_point, "costo": current.cost, "fill_rate": current.fill_rate}]
    for it in range(1, max_iterations + 1):
        neighbours = {current.reorder_point + d for d in (-step, -1, 1, step)}
        candidates = [evaluate(s) for s in sorted(neighbours) if lo <= s <= hi]
        best = min(candidates, key=lambda r: (r.cost, r.reorder_point))
        if best.cost >= current.cost:
            break                                    # óptimo local
        current = best
        trajectory.append({"iteracion": it, "rop": current.reorder_point, "costo": current.cost,
                           "fill_rate": current.fill_rate})

    ewt = current.reorder_point + int(math.ceil(mean * math.ceil(lead_time / 2)))
    if ewt <= current.reorder_point:
        ewt = current.reorder_point + 1
    return ClimbResult(start, current, q, lead_time, (lo, hi), ewt, trajectory)
