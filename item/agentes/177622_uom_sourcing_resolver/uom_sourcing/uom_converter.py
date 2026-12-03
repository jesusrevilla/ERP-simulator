"""Sub-agente 1: Conversor de Grupos UoM.

Modela las unidades de medida como un grafo de equivalencias y busca la cadena
de conversion entre dos unidades con:

- BFS  (Busqueda en Anchura): ruta con el MENOR NUMERO DE SALTOS.
- A*   (Busqueda Informada):  ruta de MENOR COSTO, donde cada salto cuesta 1 y
  un factor aproximado (redondeado) agrega una penalizacion por error de
  redondeo. Heuristica h(n) = 0 si n es la meta, 1 en otro caso (siempre hace
  falta al menos un salto mas). Como todo salto cuesta >= 1, h es admisible y
  consistente, por lo que A* garantiza la ruta optima.

Reglas de integridad (sistema experto):
- R1: Una equivalencia GLOBAL solo puede unir unidades de la MISMA dimension.
- R2: Una equivalencia entre dimensiones distintas solo es valida si es propia
      del articulo (scope = ItemCode) y esta marcada como autorizada.
- R3: Si no existe ruta y las dimensiones difieren -> BLOQUEO por dimension
      incompatible; si comparten dimension -> BLOQUEO por falta de equivalencia.
- R4: Toda la aritmetica es exacta (fracciones); solo se redondea al mostrar.
"""

from __future__ import annotations

import heapq
import itertools
from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Optional

from .models import GLOBAL_SCOPE, Conversion, Dataset

APPROX_PENALTY = 5  # costo extra por usar un factor redondeado


def fmt(value: Fraction, places: int = 6) -> str:
    """Formatea una fraccion como decimal legible sin perder la exactitud interna."""
    d = (Decimal(value.numerator) / Decimal(value.denominator)).quantize(
        Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP
    )
    s = format(d.normalize(), "f")
    return s if s not in ("-0",) else "0"


@dataclass
class ConversionPath:
    units: list[str]
    edges: list[Conversion]
    cost: float
    nodes_expanded: int

    @property
    def factor(self) -> Fraction:
        f = Fraction(1)
        for e in self.edges:
            f *= e.factor
        return f

    @property
    def exact(self) -> bool:
        return all(e.exact for e in self.edges)

    @property
    def hops(self) -> int:
        return len(self.edges)


@dataclass
class ConversionResult:
    status: str  # OK | BLOQUEADO
    item: str
    qty: Fraction
    from_uom: str
    to_uom: str
    method: str
    result: Optional[Fraction] = None
    path: Optional[ConversionPath] = None
    reason: str = ""
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "OK"

    def to_dict(self) -> dict:
        d = {
            "status": self.status,
            "item": self.item,
            "cantidad": fmt(self.qty),
            "de": self.from_uom,
            "a": self.to_uom,
            "metodo": self.method,
            "motivo": self.reason,
            "advertencias": self.warnings,
        }
        if self.ok and self.path is not None:
            d.update(
                {
                    "resultado": fmt(self.result),
                    "resultado_exacto": str(self.result),
                    "ruta": " -> ".join(self.path.units),
                    "factores": [fmt(e.factor, 8) for e in self.path.edges],
                    "saltos": self.path.hops,
                    "costo": self.path.cost,
                    "exacta": self.path.exact,
                    "nodos_expandidos": self.path.nodes_expanded,
                }
            )
        return d


class UomGraph:
    """Grafo de equivalencias de unidades, con aristas globales y por articulo."""

    def __init__(self, dataset: Dataset):
        self.ds = dataset
        self.rejected: list[tuple[Conversion, str]] = []
        self._adj: dict[str, list[Conversion]] = {}
        for conv in dataset.conversions:
            problem = self._validate(conv)
            if problem:
                self.rejected.append((conv, problem))
                continue
            for edge in (conv, conv.inverse()):
                self._adj.setdefault(edge.from_uom, []).append(edge)

    # -- reglas R1 / R2 -----------------------------------------------------
    def _validate(self, conv: Conversion) -> str:
        units = self.ds.units
        if conv.from_uom not in units or conv.to_uom not in units:
            return "Unidad no registrada en el catalogo"
        if conv.factor <= 0:
            return "Factor de conversion no positivo"
        d1, d2 = units[conv.from_uom].dimension, units[conv.to_uom].dimension
        if d1 != d2:
            if conv.scope == GLOBAL_SCOPE:
                return f"R1: equivalencia global entre dimensiones distintas ({d1}->{d2})"
            if not conv.authorized:
                return f"R2: equivalencia {d1}->{d2} sin autorizacion para {conv.scope}"
        return ""

    def neighbors(self, unit: str, item_code: str) -> list[Conversion]:
        return [
            e
            for e in self._adj.get(unit, [])
            if e.scope == GLOBAL_SCOPE or e.scope == item_code
        ]

    def dimension(self, unit: str) -> str:
        return self.ds.units[unit].dimension

    # -- Busqueda en Anchura (BFS) -----------------------------------------
    def bfs(self, item_code: str, start: str, goal: str) -> Optional[ConversionPath]:
        if start == goal:
            return ConversionPath([start], [], 0, 0)
        frontier = deque([start])
        parent: dict[str, Optional[Conversion]] = {start: None}
        expanded = 0
        while frontier:
            node = frontier.popleft()
            expanded += 1
            for edge in self.neighbors(node, item_code):
                if edge.to_uom in parent:
                    continue
                parent[edge.to_uom] = edge
                if edge.to_uom == goal:
                    return self._rebuild(parent, goal, expanded, cost=None)
                frontier.append(edge.to_uom)
        return None

    # -- A* -------------------------------------------------------------------
    @staticmethod
    def edge_cost(edge: Conversion) -> float:
        return 1 + (0 if edge.exact else APPROX_PENALTY)

    @staticmethod
    def heuristic(node: str, goal: str) -> float:
        return 0 if node == goal else 1

    def astar(self, item_code: str, start: str, goal: str) -> Optional[ConversionPath]:
        counter = itertools.count()  # desempate estable
        open_heap = [(self.heuristic(start, goal), next(counter), start)]
        g: dict[str, float] = {start: 0}
        parent: dict[str, Optional[Conversion]] = {start: None}
        closed: set[str] = set()
        expanded = 0
        while open_heap:
            _, _, node = heapq.heappop(open_heap)
            if node in closed:
                continue
            if node == goal:
                return self._rebuild(parent, goal, expanded, cost=g[goal])
            closed.add(node)
            expanded += 1
            for edge in self.neighbors(node, item_code):
                nxt = edge.to_uom
                tentative = g[node] + self.edge_cost(edge)
                if nxt not in g or tentative < g[nxt]:
                    g[nxt] = tentative
                    parent[nxt] = edge
                    heapq.heappush(
                        open_heap, (tentative + self.heuristic(nxt, goal), next(counter), nxt)
                    )
        return None

    def _rebuild(self, parent, goal, expanded, cost) -> ConversionPath:
        edges: list[Conversion] = []
        node = goal
        while parent[node] is not None:
            e = parent[node]
            edges.append(e)
            node = e.from_uom
        edges.reverse()
        if not edges:  # origen == destino
            return ConversionPath([goal], [], 0, expanded)
        units = [edges[0].from_uom] + [e.to_uom for e in edges]
        if cost is None:
            cost = sum(self.edge_cost(e) for e in edges)
        return ConversionPath(units, edges, cost, expanded)


class UomConverter:
    """Fachada del sub-agente conversor."""

    def __init__(self, dataset: Dataset, method: str = "astar"):
        self.ds = dataset
        self.graph = UomGraph(dataset)
        self.method = method

    def find_path(self, item_code: str, src: str, dst: str, method: Optional[str] = None):
        method = method or self.method
        if method == "bfs":
            return self.graph.bfs(item_code, src, dst)
        return self.graph.astar(item_code, src, dst)

    def convert(
        self, item_code: str, qty: Fraction, src: str, dst: str, method: Optional[str] = None
    ) -> ConversionResult:
        method = method or self.method
        res = ConversionResult("BLOQUEADO", item_code, Fraction(qty), src, dst, method)
        for u in (src, dst):
            if u not in self.ds.units:
                res.reason = f"Unidad '{u}' no existe en el catalogo de unidades"
                return res
        path = self.find_path(item_code, src, dst, method)
        if path is None:
            d1, d2 = self.graph.dimension(src), self.graph.dimension(dst)
            rejected = [
                c for c, why in self.graph.rejected
                if c.scope in (item_code, GLOBAL_SCOPE) and {c.from_uom, c.to_uom} == {src, dst}
            ]
            if d1 != d2:
                res.reason = (
                    f"DIMENSION_INCOMPATIBLE: {src} ({d1}) -> {dst} ({d2}) sin equivalencia "
                    f"autorizada para {item_code}"
                )
            else:
                res.reason = f"SIN_EQUIVALENCIA: no hay ruta {src} -> {dst} para {item_code}"
            if rejected:
                res.reason += " (existe una equivalencia registrada pero fue rechazada por no estar autorizada)"
            return res
        res.status = "OK"
        res.path = path
        res.result = Fraction(qty) * path.factor
        if not path.exact:
            res.warnings.append(
                "CONVERSION_APROXIMADA: la ruta usa factores redondeados; el resultado puede tener error"
            )
        if self.graph.dimension(dst) == "UnidadConteo" and res.result.denominator != 1:
            res.warnings.append(
                f"CANTIDAD_NO_ENTERA: {fmt(res.result)} {dst} no es un numero entero de empaques"
            )
        return res
