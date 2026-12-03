"""Modelos de datos del agente (equivalentes a las tablas/nodos del ERP)."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

GLOBAL_SCOPE = "GLOBAL"
VENDOR_ACTIVE = "Activo"


@dataclass(frozen=True)
class Unit:
    code: str
    name: str
    dimension: str  # Masa | Longitud | UnidadConteo


@dataclass(frozen=True)
class Conversion:
    """Arista del grafo de equivalencias: 1 <from_uom> = factor <to_uom>."""

    from_uom: str
    to_uom: str
    factor: Fraction
    exact: bool = True
    scope: str = GLOBAL_SCOPE  # GLOBAL o ItemCode (equivalencia propia del articulo)
    authorized: bool = True
    note: str = ""

    def inverse(self) -> "Conversion":
        return Conversion(
            from_uom=self.to_uom,
            to_uom=self.from_uom,
            factor=1 / self.factor,
            exact=self.exact,
            scope=self.scope,
            authorized=self.authorized,
            note=f"inversa de {self.from_uom}->{self.to_uom}",
        )


@dataclass
class Item:
    code: str
    name: str
    item_type: str
    category: str
    critical: bool
    inventory_uom: str
    on_hand: Fraction
    reorder_point: Fraction
    max_stock: Fraction
    max_lead_time_days: Optional[int] = None

    @property
    def needs_replenishment(self) -> bool:
        return self.on_hand <= self.reorder_point

    @property
    def required_qty(self) -> Fraction:
        """Cantidad a reponer (en unidad de inventario) para llegar al stock maximo."""
        return max(Fraction(0), self.max_stock - self.on_hand)


@dataclass
class Vendor:
    code: str
    name: str
    status: str
    capacity_orders: int = 99

    @property
    def is_active(self) -> bool:
        return self.status == VENDOR_ACTIVE


@dataclass(frozen=True)
class ItemVendorParams:
    """Tabla propuesta Item_Vendor_Params."""

    item: str
    vendor: str
    preferred: bool
    lead_time_days: int
    purchase_uom: str
    moq: int
    order_multiple: int
    unit_cost: Fraction


@dataclass(frozen=True)
class ConversionRequest:
    id: str
    item: str
    qty: Fraction
    from_uom: str
    to_uom: str
    context: str = ""


@dataclass
class Dataset:
    units: dict[str, Unit] = field(default_factory=dict)
    conversions: list[Conversion] = field(default_factory=list)
    items: dict[str, Item] = field(default_factory=dict)
    vendors: dict[str, Vendor] = field(default_factory=dict)
    item_vendor_params: list[ItemVendorParams] = field(default_factory=list)
    conversion_requests: list[ConversionRequest] = field(default_factory=list)

    def params_for(self, item_code: str) -> list[ItemVendorParams]:
        return [p for p in self.item_vendor_params if p.item == item_code]
