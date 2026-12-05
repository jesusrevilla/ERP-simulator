"""Pruebas unitarias: lógica proposicional, base de conocimiento, DFS y Hill Climbing."""

from itemmaster_guardian.bom import BomGraph
from itemmaster_guardian.kb import FACT_SYMBOLS, ask
from itemmaster_guardian.logic import Iff, Sym, entails, exactly_one
from itemmaster_guardian.optimizer import hill_climb, order_quantity, simulate

P, Q, R = Sym("P"), Sym("Q"), Sym("R")


# ---------------- lógica proposicional ----------------
def test_modus_ponens():
    assert entails(P >> Q, Q, {"P": True}).entailed


def test_no_entailment_y_modelo_testigo():
    res = entails(P | Q, Q, {"P": True})
    assert not res.entailed and res.satisfiable and res.model["P"] is True


def test_kb_inconsistente():
    res = entails(exactly_one(P, Q, R), R, {"P": True, "Q": True})
    assert not res.satisfiable and not res.entailed


def test_bicondicional_tres_valores():
    assert Iff(P, Q).value({"P": True}) is None
    assert Iff(P, Q).value({"P": True, "Q": True}) is True


def base_facts(**kw):
    f = {s: False for s in FACT_SYMBOLS}
    f.update(Activo=True, EsComprado=True, ProveedorAprobado=True)
    f.update(kw)
    return f


# ---------------- base de conocimiento ----------------
def test_activo_con_proveedor_puede_comprarse():
    assert ask("PuedeComprar", base_facts()).allowed


def test_obsoleto_bloquea_compra_y_explica():
    inf = ask("PuedeComprar", base_facts(Activo=False, Obsoleto=True))
    assert not inf.allowed
    assert "no bloqueado" in inf.failed_conditions


def test_bloqueo_de_calidad_bloquea_salida():
    inf = ask("PuedeSalida", base_facts(StockSuficiente=True, BloqueoCalidad=True))
    assert not inf.allowed and inf.failed_conditions == ["no bloqueado"]


def test_transferencia_requiere_destino_activo():
    f = base_facts(StockSuficiente=True, OrigenActivo=True, DestinoActivo=False)
    assert ask("PuedeTransferencia", f).failed_conditions == ["almacén destino activo"]
    f["DestinoActivo"] = True
    assert ask("PuedeTransferencia", f).allowed


def test_obsoletar_con_dependencias_requiere_sustituto():
    f = base_facts(UsadoEnBOMActiva=True)
    assert not ask("PuedeObsoletar", f).allowed
    f["TieneSustituto"] = True
    assert ask("PuedeObsoletar", f).allowed


def test_activar_fabricado_requiere_componentes_activos():
    f = base_facts(Activo=False, EnDesarrollo=True, EsComprado=False, EsFabricado=True, TieneBOM=True)
    assert not ask("PuedeActivar", f).allowed
    f["ComponentesActivos"] = True
    assert ask("PuedeActivar", f).allowed


def test_estado_sin_ciclo_de_vida_es_inconsistente():
    inf = ask("PuedeSalida", base_facts(Activo=False))
    assert not inf.consistent


# ---------------- DFS sobre la BOM ----------------
EDGES = [("PC", "SUB", 1), ("PC", "GPU", 1), ("SUB", "MB", 1), ("SUB", "RAM", 2), ("PRO", "SUB", 1)]


def test_explosion_acumula_cantidades():
    g = BomGraph(EDGES)
    assert g.requirements("PC", 10) == {"GPU": 10, "MB": 10, "RAM": 20}


def test_where_used_directo_e_indirecto():
    g = BomGraph(EDGES)
    used = {n.sku: n.depth for n in g.where_used("RAM")}
    assert used == {"SUB": 1, "PC": 2, "PRO": 2}


def test_detecta_ciclo_antes_de_insertar():
    g = BomGraph(EDGES)
    assert g.would_create_cycle("RAM", "PC") == ["RAM", "PC", "SUB", "RAM"]
    assert g.would_create_cycle("PC", "RAM") is None


def test_ciclos_existentes():
    g = BomGraph(EDGES + [("RAM", "PC", 1)])
    assert g.cycles() and set(g.cycles()[0]) == {"PC", "SUB", "RAM"}


# ---------------- Hill Climbing ----------------
DEMAND = [((d * 7) % 4) + (3 if d % 30 == 0 else 0) for d in range(1, 121)]


def test_simulacion_sin_faltantes_con_rop_alto():
    r = simulate(DEMAND, 200, 50, 10, 100)
    assert r.fill_rate == 1.0 and r.shortage_units == 0


def test_hill_climbing_mejora_y_respeta_dominio():
    res = hill_climb(DEMAND, current_rop=5, safety_stock=10, lead_time=12, unit_cost=1300, min_order_qty=10)
    lo, hi = res.domain
    assert lo == 10 and lo <= res.best.reorder_point <= hi
    assert res.best.cost <= res.start.cost
    assert res.best.fill_rate >= res.start.fill_rate
    assert res.early_warning > res.best.reorder_point
    costs = [t["costo"] for t in res.trajectory]
    assert costs == sorted(costs, reverse=True)          # cada paso mejora


def test_mayor_lead_time_exige_mayor_punto_de_reorden():
    short = hill_climb(DEMAND, 10, 5, 5, 11500, 5)
    long = hill_climb(DEMAND, 10, 5, 28, 11500, 5)
    assert long.best.reorder_point > short.best.reorder_point


def test_lote_respeta_minimo_del_proveedor():
    assert order_quantity(DEMAND, 1.5, 500) >= 500
