"""Búsqueda en Profundidad (DFS) sobre la lista de materiales (BOM).

* explode():   componentes directos e indirectos con cantidad acumulada
* where_used(): ensambles que usan un artículo directa o indirectamente
* path_to():   camino entre dos artículos (para detectar si una liga nueva cierra un ciclo)
* cycles():    ciclos existentes (DFS con colores blanco / gris / negro)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Node:
    sku: str
    depth: int
    path: list[str]
    quantity: float


class BomGraph:
    def __init__(self, edges: list[tuple[str, str, float]]):
        self.children: dict[str, list[tuple[str, float]]] = {}
        self.parents: dict[str, list[tuple[str, float]]] = {}
        for parent, child, qty in edges:
            self.children.setdefault(parent, []).append((child, float(qty)))
            self.parents.setdefault(child, []).append((parent, float(qty)))
        for d in (self.children, self.parents):
            for k in d:
                d[k].sort()
        self.visited_count = 0     # nodos visitados en la última búsqueda (evidencia)

    def _dfs(self, start: str, adjacency: dict) -> list[Node]:
        out: list[Node] = []
        stack = [(start, 0, [start], 1.0)]
        self.visited_count = 0
        while stack:
            sku, depth, path, qty = stack.pop()
            self.visited_count += 1
            if sku != start:
                out.append(Node(sku, depth, path, qty))
            for nxt, q in reversed(adjacency.get(sku, [])):
                if nxt in path:            # protección contra ciclos ya existentes
                    continue
                stack.append((nxt, depth + 1, path + [nxt], qty * q))
        return out

    def explode(self, sku: str) -> list[Node]:
        return self._dfs(sku, self.children)

    def where_used(self, sku: str) -> list[Node]:
        return self._dfs(sku, self.parents)

    def requirements(self, sku: str, quantity: float) -> dict[str, float]:
        """Cantidad total de cada componente hoja para fabricar `quantity` unidades."""
        req: dict[str, float] = {}
        for node in self.explode(sku):
            if node.sku not in self.children:
                req[node.sku] = req.get(node.sku, 0.0) + node.quantity * quantity
        return req

    def path_to(self, start: str, goal: str) -> list[str] | None:
        stack, seen = [(start, [start])], {start}
        self.visited_count = 0
        while stack:
            sku, path = stack.pop()
            self.visited_count += 1
            if sku == goal:
                return path
            for nxt, _ in reversed(self.children.get(sku, [])):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append((nxt, path + [nxt]))
        return None

    def would_create_cycle(self, parent: str, component: str) -> list[str] | None:
        """Agregar parent -> component cierra un ciclo si ya existe un camino component ->* parent."""
        if parent == component:
            return [parent, parent]
        path = self.path_to(component, parent)
        return [parent] + path if path else None

    def cycles(self) -> list[list[str]]:
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {}
        found: list[list[str]] = []
        nodes = sorted(set(self.children) | set(self.parents))

        def visit(u: str, stack: list[str]):
            color[u] = GRAY
            stack.append(u)
            for v, _ in self.children.get(u, []):
                if color.get(v, WHITE) == GRAY:
                    found.append(stack[stack.index(v):] + [v])
                elif color.get(v, WHITE) == WHITE:
                    visit(v, stack)
            stack.pop()
            color[u] = BLACK

        for n in nodes:
            if color.get(n, WHITE) == WHITE:
                visit(n, [])
        return found
