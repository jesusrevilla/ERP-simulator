"""Base de conocimiento del ItemMaster Guardian.

Hechos (se leen del ERP para cada artículo y operación):
    Activo, Obsoleto, EnDesarrollo, Suspendido   estado del ciclo de vida (EVT-402)
    BloqueoCalidad                               QualityHold
    EsComprado, EsFabricado                      ProcurementType
    ProveedorAprobado                            existe Item_Supplier aprobado (EVT-403)
    TieneBOM, ComponentesActivos                 BOM propia y todos sus componentes (DFS) activos
    UsadoEnBOMActiva                             algún ensamble activo lo usa directa o indirectamente (DFS)
    TieneSustituto                               se indicó un sustituto activo
    StockSuficiente, OrigenActivo, DestinoActivo condiciones del movimiento (BPMN item-master.mmd)

Reglas (definiciones bicondicionales): ver RULES.
"""

from __future__ import annotations

from dataclasses import dataclass

from .logic import Expr, Iff, Sym, conjoin, entails, exactly_one

A, O, D, S = Sym("Activo"), Sym("Obsoleto"), Sym("EnDesarrollo"), Sym("Suspendido")
QH, EC, EF, PA = Sym("BloqueoCalidad"), Sym("EsComprado"), Sym("EsFabricado"), Sym("ProveedorAprobado")
BOM, CA, U, SUB = Sym("TieneBOM"), Sym("ComponentesActivos"), Sym("UsadoEnBOMActiva"), Sym("TieneSustituto")
ST, OA, DA = Sym("StockSuficiente"), Sym("OrigenActivo"), Sym("DestinoActivo")
B = Sym("Bloqueado")

FACT_SYMBOLS = ["Activo", "Obsoleto", "EnDesarrollo", "Suspendido", "BloqueoCalidad", "EsComprado",
                "EsFabricado", "ProveedorAprobado", "TieneBOM", "ComponentesActivos", "UsadoEnBOMActiva",
                "TieneSustituto", "StockSuficiente", "OrigenActivo", "DestinoActivo"]


@dataclass(frozen=True)
class Rule:
    action: str                       # símbolo derivado (p. ej. PuedeComprar)
    description: str
    conditions: tuple[tuple[str, Expr], ...]   # (etiqueta legible, condición); la regla es action ↔ ∧ condiciones

    @property
    def symbol(self) -> Sym:
        return Sym(self.action)

    def sentence(self) -> Expr:
        return Iff(self.symbol, conjoin(c for _, c in self.conditions))


RULES = {r.action: r for r in [
    Rule("PuedeComprar", "Generar orden de compra", (
        ("activo o en desarrollo", A | D), ("no bloqueado", ~B), ("es de compra", EC),
        ("proveedor aprobado", PA))),
    Rule("PuedeProducir", "Generar orden de producción", (
        ("activo", A), ("no bloqueado", ~B), ("es fabricado", EF), ("tiene BOM", BOM),
        ("todos los componentes activos", CA))),
    Rule("PuedeSalida", "Salida de almacén", (
        ("activo", A), ("no bloqueado", ~B), ("stock suficiente", ST))),
    Rule("PuedeEntrada", "Entrada a almacén", (
        ("activo o en desarrollo", A | D), ("no bloqueado", ~B), ("almacén destino activo", DA))),
    Rule("PuedeTransferencia", "Transferencia entre almacenes", (
        ("activo", A), ("no bloqueado", ~B), ("stock suficiente en origen", ST),
        ("almacén origen activo", OA), ("almacén destino activo", DA))),
    Rule("PuedeUsarEnBOM", "Usarse como componente de una BOM", (
        ("activo o en desarrollo", A | D), ("no bloqueado", ~B))),
    Rule("PuedeObsoletar", "Marcar como Obsoleto", (
        ("activo o suspendido", A | S), ("no se usa en BOM activa o tiene sustituto", ~U | SUB))),
    Rule("PuedeActivar", "Pasar a Activo", (
        ("en desarrollo o suspendido", D | S), ("sin bloqueo de calidad", ~QH),
        ("si es de compra, proveedor aprobado", EC >> PA),
        ("si es fabricado, BOM con componentes activos", EF >> (BOM & CA)))),
    Rule("PuedeSuspender", "Pasar a Suspendido", (("activo", A),)),
]}

BACKGROUND = [
    ("Un solo estado de ciclo de vida", exactly_one(A, O, D, S)),
    ("Compra o fabricación, no ambas", Iff(EC, ~EF)),
    ("Bloqueado = obsoleto, suspendido o con bloqueo de calidad", Iff(B, O | S | QH)),
]


def knowledge_base() -> Expr:
    return conjoin([s for _, s in BACKGROUND] + [r.sentence() for r in RULES.values()])


@dataclass
class Inference:
    action: str
    allowed: bool
    consistent: bool
    models_checked: int
    failed_conditions: list[str]
    facts: dict[str, bool]


def ask(action: str, facts: dict[str, bool]) -> Inference:
    """¿KB ∧ hechos ⊨ acción? Si no, explica qué condiciones de la regla no se cumplen."""
    rule = RULES[action]
    kb = knowledge_base()
    res = entails(kb, rule.symbol, facts)
    failed = []
    if res.satisfiable and not res.entailed:
        model = res.model
        failed = [label for label, cond in rule.conditions if cond.value(model) is False]
    return Inference(action, res.entailed, res.satisfiable, res.models_checked, failed, dict(facts))
