"""Lógica proposicional y Model Checking (TT-ENTAILS) para el agente basado en conocimiento.

Las sentencias se construyen con operadores de Python:
    ~A          negación          A & B   conjunción
    A | B       disyunción        A >> B  implicación
    Iff(A, B)   bicondicional

`entails(kb, alfa, hechos)` enumera modelos (tabla de verdad) con evaluación
parcial: en cuanto la base de conocimiento es falsa en un modelo parcial, se
poda esa rama. Devuelve también cuántos modelos se revisaron (evidencia).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


class Expr:
    def __and__(self, other):    return And(self, other)
    def __or__(self, other):     return Or(self, other)
    def __invert__(self):        return Not(self)
    def __rshift__(self, other): return Implies(self, other)

    def symbols(self) -> set[str]:
        raise NotImplementedError

    def value(self, model: dict[str, bool]) -> bool | None:
        """Evaluación con lógica de tres valores (None = indeterminado en un modelo parcial)."""
        raise NotImplementedError


@dataclass(frozen=True)
class Sym(Expr):
    name: str
    def symbols(self): return {self.name}
    def value(self, m): return m.get(self.name)
    def __str__(self): return self.name


@dataclass(frozen=True)
class Not(Expr):
    a: Expr
    def symbols(self): return self.a.symbols()
    def value(self, m):
        v = self.a.value(m)
        return None if v is None else not v
    def __str__(self): return f"¬{self.a}"


@dataclass(frozen=True)
class And(Expr):
    a: Expr
    b: Expr
    def symbols(self): return self.a.symbols() | self.b.symbols()
    def value(self, m):
        x, y = self.a.value(m), self.b.value(m)
        if x is False or y is False:
            return False
        if x is None or y is None:
            return None
        return True
    def __str__(self): return f"({self.a} ∧ {self.b})"


@dataclass(frozen=True)
class Or(Expr):
    a: Expr
    b: Expr
    def symbols(self): return self.a.symbols() | self.b.symbols()
    def value(self, m):
        x, y = self.a.value(m), self.b.value(m)
        if x is True or y is True:
            return True
        if x is None or y is None:
            return None
        return False
    def __str__(self): return f"({self.a} ∨ {self.b})"


@dataclass(frozen=True)
class Implies(Expr):
    a: Expr
    b: Expr
    def symbols(self): return self.a.symbols() | self.b.symbols()
    def value(self, m): return Or(Not(self.a), self.b).value(m)
    def __str__(self): return f"({self.a} → {self.b})"


@dataclass(frozen=True)
class Iff(Expr):
    a: Expr
    b: Expr
    def symbols(self): return self.a.symbols() | self.b.symbols()
    def value(self, m):
        x, y = self.a.value(m), self.b.value(m)
        if x is None or y is None:
            return None
        return x == y
    def __str__(self): return f"({self.a} ↔ {self.b})"


def conjoin(exprs: Iterable[Expr]) -> Expr:
    exprs = list(exprs)
    out = exprs[0]
    for e in exprs[1:]:
        out = And(out, e)
    return out


def exactly_one(*syms: Expr) -> Expr:
    at_least = syms[0]
    for s in syms[1:]:
        at_least = Or(at_least, s)
    at_most = [Not(And(a, b)) for i, a in enumerate(syms) for b in syms[i + 1:]]
    return conjoin([at_least, *at_most])


@dataclass
class EntailmentResult:
    entailed: bool
    satisfiable: bool          # ¿existe al menos un modelo de KB ∧ hechos?
    models_checked: int
    model: dict[str, bool] | None   # un modelo que satisface KB ∧ hechos (para explicar)


def entails(kb: Expr, alpha: Expr, facts: dict[str, bool]) -> EntailmentResult:
    """KB ∧ hechos ⊨ alfa, por enumeración de modelos (TT-ENTAILS con poda)."""
    symbols = sorted((kb.symbols() | alpha.symbols()) - set(facts))
    stats = {"checked": 0, "witness": None, "sat": False}

    def check_all(remaining: list[str], model: dict[str, bool]) -> bool:
        kb_val = kb.value(model)
        if kb_val is False:                 # rama imposible: KB falsa -> alfa se cumple por vacuidad
            stats["checked"] += 1
            return True
        if not remaining:
            stats["checked"] += 1
            stats["sat"] = True
            if stats["witness"] is None:
                stats["witness"] = dict(model)
            return bool(alpha.value(model))
        first, rest = remaining[0], remaining[1:]
        return (check_all(rest, {**model, first: True}) and
                check_all(rest, {**model, first: False}))

    result = check_all(symbols, dict(facts))
    return EntailmentResult(result and stats["sat"], stats["sat"], stats["checked"], stats["witness"])
