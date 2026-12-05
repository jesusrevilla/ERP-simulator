import json
import os
import random

import pytest

from src.agente_174177 import (
    APROBAR_PLAN,
    ARCHIVO_AGENTE,
    ARCHIVO_STOCK,
    ESCALAR_INCIDENCIA,
    INFACTIBLE,
    PLAN_OPTIMO,
    RAIZ_REPO,
    RECHAZADO,
    RECHAZAR,
    SIN_TRANSFERENCIA,
    Escenario,
    Paso,
    Plan,
    Ruta,
    Solicitud,
    cargar_agente,
    comparar_algoritmos,
    ejecutar_agente,
    escenario_demo,
    escenario_desde_repo,
    planificar,
    resolver,
    solicitud_demo,
    validar_plan,
)

ACCION_SIN_TRANSFERENCIA = SIN_TRANSFERENCIA


def test_plan_multisalto_es_el_mas_barato():
    plan = planificar(escenario_demo(), solicitud_demo(), algoritmo="astar")
    assert plan.estado == PLAN_OPTIMO
    assert plan.costo_total == 35
    assert plan.movimientos == 2
    assert [(p.origen, p.destino) for p in plan.pasos] == [
        ("ALM-CENTRAL", "ALM-NORTE"),
        ("ALM-NORTE", "ALM-PROD"),
    ]
    # La ruta directa CENTRAL -> PROD costaria 80.
    assert plan.costo_total < 80


def test_astar_y_ucs_coinciden_en_costo():
    planes = comparar_algoritmos(escenario_demo(), solicitud_demo())
    assert planes["astar"].objetivo == planes["ucs"].objetivo
    assert planes["astar"].nodos_expandidos <= planes["ucs"].nodos_expandidos


def test_almacen_inactivo_no_cede_ni_recibe():
    plan = planificar(escenario_demo(), solicitud_demo())
    usados = {p.origen for p in plan.pasos} | {p.destino for p in plan.pasos}
    assert "ALM-OESTE" not in usados  # activo=False aunque tiene 200 pzas


def test_destino_inactivo_se_rechaza():
    esc = escenario_demo()
    esc.activos["ALM-PROD"] = False
    plan = planificar(esc, solicitud_demo())
    assert plan.estado == RECHAZADO
    assert resolver(esc, solicitud_demo()).accion == RECHAZAR


def test_sin_transferencia_cuando_el_solicitante_ya_cubre():
    sol = Solicitud("SSD001", "ALM-CENTRAL", 50)
    assert planificar(escenario_demo(), sol).estado == SIN_TRANSFERENCIA
    assert resolver(escenario_demo(), sol).accion == ACCION_SIN_TRANSFERENCIA


def test_excedente_insuficiente_escala_incidencia():
    sol = Solicitud("SSD001", "ALM-PROD", 500)
    assert planificar(escenario_demo(), sol).estado == INFACTIBLE
    assert resolver(escenario_demo(), sol).accion == ESCALAR_INCIDENCIA


def test_relajar_safety_del_destino_habilita_un_plan():
    sol = Solicitud("SSD001", "ALM-PROD", 155)
    assert planificar(escenario_demo(), sol).estado == INFACTIBLE
    relajado = planificar(escenario_demo(), sol, respetar_safety_destino=False)
    assert relajado.estado == PLAN_OPTIMO
    decision = resolver(escenario_demo(), sol)
    assert decision.accion == ESCALAR_INCIDENCIA
    assert any("aprobacion manual" in a for a in decision.alertas)


def test_sin_ruta_hacia_el_solicitante_es_infactible():
    esc = escenario_demo()
    esc.rutas = [r for r in esc.rutas if r.destino != "ALM-PROD"]
    assert planificar(esc, solicitud_demo()).estado == INFACTIBLE


def test_ningun_almacen_queda_bajo_safety_ni_negativo():
    esc = escenario_demo()
    plan = planificar(esc, solicitud_demo())
    for w, qty in plan.stock_final.items():
        if w != "ALM-OESTE" and w != "ALM-PROD":
            assert qty >= esc.safety(w) or qty >= esc.stock[w]
        assert qty >= 0
    assert plan.stock_final["ALM-PROD"] >= 60 + esc.safety("ALM-PROD")


def test_conserva_el_total_de_piezas():
    esc = escenario_demo()
    plan = planificar(esc, solicitud_demo())
    assert sum(plan.stock_final.values()) == sum(esc.stock.values())


def test_peso_tiempo_puede_cambiar_la_ruta_elegida():
    esc = Escenario(
        item_code="X",
        stock={"A": 100, "B": 0},
        safety_stock=0,
        activos={"A": True, "B": True},
        rutas=[
            Ruta("A", "B", tiempo_traslado=100, costo_traslado=1),
        ],
    )
    sol = Solicitud("X", "B", 10)
    plan = planificar(esc, sol, peso_tiempo=0.5)
    assert plan.objetivo == pytest.approx(51)


# ----------------------------- Validador -----------------------------------

def test_validador_acepta_el_plan_del_planificador():
    esc = escenario_demo()
    plan = planificar(esc, solicitud_demo())
    assert validar_plan(esc, solicitud_demo(), plan).valido


def test_validador_detecta_violacion_de_safety_stock():
    esc = escenario_demo()
    mal = Plan(
        estado=PLAN_OPTIMO,
        algoritmo="manual",
        pasos=[Paso("ALM-NORTE", "ALM-PROD", 50, costo=20, tiempo=25)],
    )
    r = validar_plan(esc, solicitud_demo(), mal)
    assert not r.valido
    assert any("SafetyStock" in e for e in r.errores)


def test_validador_detecta_almacen_inactivo_y_ruta_inexistente():
    esc = escenario_demo()
    mal = Plan(
        estado=PLAN_OPTIMO,
        algoritmo="manual",
        pasos=[
            Paso("ALM-OESTE", "ALM-PROD", 65, costo=5, tiempo=10),
            Paso("ALM-SUR", "ALM-CENTRAL", 5, costo=1, tiempo=1),
        ],
    )
    errores = validar_plan(esc, solicitud_demo(), mal).errores
    assert any("origen esta inactivo" in e for e in errores)
    assert any("no existe ruta" in e for e in errores)


def test_validador_detecta_que_no_cubre_la_salida():
    esc = escenario_demo()
    corto = Plan(
        estado=PLAN_OPTIMO,
        algoritmo="manual",
        pasos=[Paso("ALM-NORTE", "ALM-PROD", 10, costo=20, tiempo=25)],
    )
    r = validar_plan(esc, solicitud_demo(), corto)
    assert not r.valido
    assert any("necesita al menos" in e for e in r.errores)


def test_decision_aprobar_plan_en_el_caso_base():
    decision = resolver(escenario_demo(), solicitud_demo())
    assert decision.accion == APROBAR_PLAN
    assert decision.validacion.valido


# ------------------- A* contra UCS en escenarios aleatorios ----------------

def _escenario_aleatorio(semilla: int) -> Escenario:
    rng = random.Random(semilla)
    nombres = [f"W{i}" for i in range(rng.randint(3, 6))]
    stock = {w: rng.randint(0, 120) for w in nombres}
    activos = {w: rng.random() > 0.15 for w in nombres}
    activos[nombres[0]] = True
    rutas = [
        Ruta(a, b, rng.randint(1, 60), rng.randint(1, 50))
        for a in nombres
        for b in nombres
        if a != b and rng.random() < 0.55
    ]
    return Escenario("ITEM", stock, rng.choice([0, 10, 20]), activos, rutas)


@pytest.mark.parametrize("semilla", range(60))
def test_astar_nunca_pierde_contra_ucs(semilla):
    esc = _escenario_aleatorio(semilla)
    sol = Solicitud("ITEM", "W0", random.Random(semilla).randint(10, 150))
    astar = planificar(esc, sol, "astar")
    ucs = planificar(esc, sol, "ucs")
    assert astar.estado == ucs.estado
    if astar.estado == PLAN_OPTIMO:
        assert astar.objetivo == pytest.approx(ucs.objetivo)
        assert astar.movimientos == ucs.movimientos
        assert validar_plan(esc, sol, astar).valido
        assert validar_plan(esc, sol, ucs).valido


# ------------------- Datos reales del repo (sin simulacion) ----------------

def test_repo_stock_por_almacen_sale_de_la_tabla_de_la_prueba_funcional():
    esc = escenario_desde_repo("SSD001")
    assert esc.stock == {"WH-PROD": 0, "WH-CENT": 15, "WH-QUAR": 0}
    gpu = escenario_desde_repo("GPU001")
    assert gpu.stock == {"WH-PROD": 0, "WH-CENT": 5, "WH-QUAR": 3}


def test_repo_cuarentena_queda_inactiva_por_include_in_mrp_false():
    esc = escenario_desde_repo("GPU001")
    assert esc.activos == {"WH-PROD": True, "WH-CENT": True, "WH-QUAR": False}
    # WH-QUAR tiene 3 RTX pero no puede ceder piezas.
    d = resolver(esc, Solicitud("GPU001", "WH-PROD", 5), respetar_safety_destino=False)
    assert all(p.origen != "WH-QUAR" for p in d.plan.pasos)


def test_repo_gpu_no_alcanza_sin_violar_safety_y_escala():
    # WH-CENT tiene 5, SafetyStock 2 -> solo puede ceder 3; WH-PROD necesita 5 + 2.
    esc = escenario_desde_repo("GPU001")
    d = resolver(esc, Solicitud("GPU001", "WH-PROD", 5))
    assert d.accion == ESCALAR_INCIDENCIA


def test_repo_articulo_inexistente_falla_con_mensaje_claro():
    with pytest.raises(ValueError):
        escenario_desde_repo("NOEXISTE")


# ----------------------- Agente definido en el JSON ------------------------

RUTA_JSON = os.path.join(RAIZ_REPO, ARCHIVO_AGENTE)


def test_json_del_agente_tiene_formato_isa95_y_los_subagentes():
    with open(RUTA_JSON, encoding="utf-8") as f:
        doc = json.load(f)
    area = doc["OperationsEvent"]["DataArea"]
    assert area["OperationsEventClass"]["ID"] == "WAREHOUSE-TRANSFER-PLANNER-174177"
    ids = [e["ID"] for e in area["OperationsEvent"]]
    assert "AGT-03-01-TRANSFER-PLAN" in ids  # Sub-agente Planificador
    assert "AGT-03-02-PLAN-VALIDATION" in ids  # Sub-agente Validador
    for ev in area["OperationsEvent"]:
        assert ev["EventProperty"], ev["ID"]
    cfg = doc["AgentConfig"]
    assert cfg["Matricula"] == "174177"
    assert cfg["Tema"] == "Item Master"


def test_los_archivos_de_datos_del_json_existen_en_el_repo():
    cfg = cargar_agente()
    assert cfg["Datos"]["Stock"] == ARCHIVO_STOCK.replace(os.sep, "/")
    for clave in ("Stock", "Seeds"):
        assert os.path.exists(os.path.join(RAIZ_REPO, cfg["Datos"][clave]))


def test_ejecutar_el_agente_coincide_con_el_resultado_esperado_del_json():
    esperado = cargar_agente()["ResultadoEsperado"]
    decision, esc, _ = ejecutar_agente()
    assert decision.accion == esperado["Accion"] == APROBAR_PLAN
    assert decision.plan.costo_total == esperado["CostoTotal"]
    assert decision.plan.movimientos == esperado["Movimientos"]
    assert decision.plan.objetivo == decision.plan_ucs.objetivo == esperado["CostoOptimoUCS"]
    assert esc.stock == esperado["StockInicial"]
    pasos = [
        {"AlmacenOrigen": p.origen, "AlmacenDestino": p.destino, "Cantidad": p.cantidad}
        for p in decision.plan.pasos
    ]
    assert pasos == esperado["Pasos"]
    assert decision.validacion.valido


def test_el_agente_del_json_escala_si_la_solicitud_excede_el_excedente():
    decision, _, _ = ejecutar_agente(solicitud=Solicitud("SSD001", "WH-PROD", 500))
    assert decision.accion == ESCALAR_INCIDENCIA


def test_el_agente_del_json_falla_con_un_item_desconocido():
    with pytest.raises(ValueError):
        ejecutar_agente(solicitud=Solicitud("NOEXISTE", "WH-PROD", 5))
