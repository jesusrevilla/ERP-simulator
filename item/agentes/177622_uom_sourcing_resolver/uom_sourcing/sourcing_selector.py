"""Sub-agente 2: Selector de Proveedor Preferente y MOQ.

Para cada articulo que requiere reposicion se debe asignar UN proveedor.
Se modela como un problema de asignacion con restricciones:

- Variables:   articulos que necesitan reabasto.
- Dominio:     proveedores vinculados al articulo (Item_Vendor_Params).
- Restricciones (poda del dominio):
    C1 proveedor Activo (se descartan socios Bloqueados)
    C2 lead time <= tiempo maximo de reposicion del articulo
    C3 existe conversion valida unidad de inventario <-> unidad de compra
    C4 el proveedor tiene capacidad disponible de ordenes en esta corrida

Estrategia de busqueda:
- MRV (Minimum Remaining Values): en cada paso se elige el articulo con MENOS
  proveedores validos restantes (el mas restringido). El dominio se recalcula
  despues de cada asignacion (forward checking sobre la capacidad).
- Greedy Best-First: para ese articulo se elige el proveedor con menor
  heuristica h(v):
      h(v) = LeadTimeDays
           + W_SOBRECOMPRA * (exceso_recibido / requerido)
           + PENAL_NO_PREFERENTE (si no es el preferente)
           + PENAL_APROX        (si la conversion usa factores redondeados)
  La cantidad a pedir se ajusta al MOQ y al multiplo de compra.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

from .models import Dataset, Item, ItemVendorParams
from .uom_converter import UomConverter, fmt


@dataclass
class SourcingConfig:
    overbuy_weight: float = 10.0       # dias equivalentes por 100% de sobrecompra
    non_preferred_penalty: float = 3.0
    approx_conversion_penalty: float = 2.0
    auto_approve_max_overbuy: float = 0.20  # 20%
    alert_overbuy: float = 0.50             # 50%


@dataclass
class Candidate:
    params: ItemVendorParams
    vendor_name: str
    required_purchase: Fraction     # requerido expresado en unidad de compra (exacto)
    order_qty: int                  # cantidad a pedir (ajustada a MOQ / multiplo)
    received_inventory: Fraction    # lo que entra al inventario (unidad de inventario)
    overbuy_ratio: Fraction
    exact_conversion: bool
    conversion_path: str
    heuristic: float
    total_cost: Fraction

    def to_dict(self) -> dict:
        return {
            "proveedor": self.params.vendor,
            "nombre": self.vendor_name,
            "preferente": self.params.preferred,
            "lead_time_dias": self.params.lead_time_days,
            "unidad_compra": self.params.purchase_uom,
            "moq": self.params.moq,
            "multiplo": self.params.order_multiple,
            "requerido_en_unidad_compra": fmt(self.required_purchase, 4),
            "cantidad_a_pedir": self.order_qty,
            "recibido_en_unidad_inventario": fmt(self.received_inventory, 4),
            "sobrecompra_pct": round(float(self.overbuy_ratio) * 100, 2),
            "conversion": self.conversion_path,
            "conversion_exacta": self.exact_conversion,
            "costo_total_mxn": round(float(self.total_cost), 2),
            "h": round(self.heuristic, 3),
        }


@dataclass
class Pruned:
    vendor: str
    reason: str


@dataclass
class ItemDecision:
    item: Item
    required: Fraction
    step: int
    domain_size: int
    candidates: list[Candidate] = field(default_factory=list)
    pruned: list[Pruned] = field(default_factory=list)
    chosen: Optional[Candidate] = None
    status: str = ""  # APROBACION_AUTOMATICA | REQUIERE_REVISION | ESCALADO

    def to_dict(self) -> dict:
        return {
            "paso_mrv": self.step,
            "articulo": self.item.code,
            "nombre": self.item.name,
            "critico": self.item.critical,
            "unidad_inventario": self.item.inventory_uom,
            "existencia": fmt(self.item.on_hand),
            "punto_reorden": fmt(self.item.reorder_point),
            "requerido": fmt(self.required),
            "tamano_dominio": self.domain_size,
            "estado": self.status,
            "elegido": self.chosen.to_dict() if self.chosen else None,
            "candidatos": [c.to_dict() for c in sorted(self.candidates, key=lambda c: c.heuristic)],
            "descartados": [{"proveedor": p.vendor, "motivo": p.reason} for p in self.pruned],
        }


def round_order_qty(required: Fraction, moq: int, multiple: int) -> int:
    """Cantidad minima entera que cubre lo requerido, >= MOQ y multiplo del multiplo de compra."""
    multiple = max(1, multiple)
    q = max(math.ceil(required), moq)
    return math.ceil(q / multiple) * multiple


class SourcingSelector:
    def __init__(self, dataset: Dataset, converter: UomConverter, config: SourcingConfig | None = None):
        self.ds = dataset
        self.conv = converter
        self.cfg = config or SourcingConfig()

    # -- evaluacion de un proveedor (incluye restricciones C1..C4) -----------
    def evaluate(self, item: Item, required: Fraction, p: ItemVendorParams, capacity: dict[str, int]):
        vendor = self.ds.vendors.get(p.vendor)
        if vendor is None:
            return Pruned(p.vendor, "Proveedor no existe en el maestro")
        if not vendor.is_active:
            return Pruned(p.vendor, f"C1: proveedor {vendor.status}")
        if item.max_lead_time_days is not None and p.lead_time_days > item.max_lead_time_days:
            return Pruned(
                p.vendor,
                f"C2: lead time {p.lead_time_days} d > maximo {item.max_lead_time_days} d",
            )
        to_purchase = self.conv.convert(item.code, required, item.inventory_uom, p.purchase_uom)
        if not to_purchase.ok:
            return Pruned(p.vendor, f"C3: {to_purchase.reason}")
        if capacity.get(p.vendor, 0) <= 0:
            return Pruned(p.vendor, "C4: proveedor sin capacidad de ordenes en esta corrida")

        order_qty = round_order_qty(to_purchase.result, p.moq, p.order_multiple)
        back = self.conv.convert(item.code, Fraction(order_qty), p.purchase_uom, item.inventory_uom)
        received = back.result
        overbuy = (received - required) / required if required else Fraction(0)
        exact = to_purchase.path.exact and back.path.exact
        h = (
            p.lead_time_days
            + self.cfg.overbuy_weight * float(overbuy)
            + (0 if p.preferred else self.cfg.non_preferred_penalty)
            + (0 if exact else self.cfg.approx_conversion_penalty)
        )
        return Candidate(
            params=p,
            vendor_name=vendor.name,
            required_purchase=to_purchase.result,
            order_qty=order_qty,
            received_inventory=received,
            overbuy_ratio=overbuy,
            exact_conversion=exact,
            conversion_path=" -> ".join(to_purchase.path.units),
            heuristic=h,
            total_cost=p.unit_cost * order_qty,
        )

    def domain(self, item: Item, required: Fraction, capacity: dict[str, int]):
        cands, pruned = [], []
        for p in self.ds.params_for(item.code):
            r = self.evaluate(item, required, p, capacity)
            (cands if isinstance(r, Candidate) else pruned).append(r)
        return cands, pruned

    # -- Greedy + MRV dinamico ------------------------------------------------
    def run(self) -> tuple[list[ItemDecision], list[str]]:
        pending = [i for i in self.ds.items.values() if i.needs_replenishment and i.required_qty > 0]
        capacity = {code: v.capacity_orders for code, v in self.ds.vendors.items()}
        decisions: list[ItemDecision] = []
        trace: list[str] = []
        step = 0
        while pending:
            step += 1
            # Recalcular dominios (forward checking) y escoger por MRV
            scored = []
            for it in pending:
                cands, pruned = self.domain(it, it.required_qty, capacity)
                scored.append((len(cands), not it.critical, it.code, it, cands, pruned))
            scored.sort(key=lambda t: (t[0], t[1], t[2]))
            trace.append(
                f"Paso {step} | dominios: "
                + ", ".join(f"{t[2]}={t[0]}" for t in scored)
                + f" -> MRV elige {scored[0][2]}"
            )
            size, _, _, item, cands, pruned = scored[0]
            dec = ItemDecision(item, item.required_qty, step, size, cands, pruned)
            if not cands:
                dec.status = "ESCALADO"
            else:
                best = min(cands, key=lambda c: (c.heuristic, not c.params.preferred, c.params.vendor))
                dec.chosen = best
                capacity[best.params.vendor] -= 1
                auto = (
                    best.params.preferred
                    and best.exact_conversion
                    and best.overbuy_ratio <= Fraction(str(self.cfg.auto_approve_max_overbuy))
                )
                dec.status = "APROBACION_AUTOMATICA" if auto else "REQUIERE_REVISION"
                trace.append(
                    f"        Greedy: {item.code} -> {best.params.vendor} (h={best.heuristic:.2f}); "
                    + "; ".join(f"{c.params.vendor}:h={c.heuristic:.2f}" for c in cands)
                )
            decisions.append(dec)
            pending.remove(item)
        return decisions, trace
