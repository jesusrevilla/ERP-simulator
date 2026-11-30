"""Pruebas del planificador (ciclo completo del agente en modo memoria)."""
import json

import calculo
from agente_cuellos_botella import ejecutar
from planificador import construir_estado, planear


def _plan(esc):
    estado = construir_estado(esc["periodo"], esc["parametros"], calculo.carga_por_centro(esc),
                              calculo.asignaciones(esc), calculo.alternativas(esc))
    return planear(estado)


def test_secuencia_de_acciones_del_escenario(escenario):
    acciones = [(a["regla"], a["centro"], a.get("folio")) for a in _plan(escenario)["acciones"]]
    assert acciones == [
        ("R05", "CT-GRA-01", "OP-104"),
        ("R04", "CT-ENS-01", "OP-102"),
        ("R05", "CT-GRA-01", "OP-105"),
        ("R06", "CT-GRA-01", None),
    ]


def test_atiende_primero_el_centro_mas_saturado(escenario):
    traza = _plan(escenario)["traza"]
    assert traza[0]["elegida"] == "R05@CT-GRA-01"


def test_el_plan_quita_todos_los_cuellos_que_no_se_escalaron(escenario):
    plan = _plan(escenario)
    escalados = {a["centro"] for a in plan["acciones"] if a["tipo"] == "ESCALAMIENTO"}
    for c in plan["carga_final"]:
        if c["utilizacion"] is not None and c["centro"] not in escalados:
            assert c["utilizacion"] < 1.0, c


def test_la_carga_total_baja_solo_por_ordenes_reprogramadas(escenario):
    plan = _plan(escenario)
    inicial = sum(c["carga_min"] for c in plan["carga_inicial"])
    final = sum(c["carga_min"] for c in plan["carga_final"])
    reprogramadas = set(plan["ordenes_reprogramadas"])
    quitada = sum(a["minutos"] for a in calculo.asignaciones(escenario) if a["folio"] in reprogramadas)
    # la reasignación agrega tiempo por el factor del centro alterno (1.1 en ENS-02)
    extra_reasignacion = 0.1 * 90 * 10
    assert round(final, 2) == round(inicial - quitada + extra_reasignacion, 2)


def test_sin_cuellos_no_hay_acciones(escenario):
    escenario["ordenes_produccion"] = [o for o in escenario["ordenes_produccion"] if o["folio"] == "OP-103"]
    plan = _plan(escenario)
    assert plan["acciones"] == []
    assert [a for a in plan["alertas_iniciales"] if a["regla"] == "R01"] == []


def test_ejecucion_completa_genera_evidencias(tmp_path):
    r = ejecutar("memoria", calculo.Path(__file__).resolve().parents[1] / "datos" / "escenario_rutas.json",
                 tmp_path)
    assert (tmp_path / "reporte_memoria.md").exists()
    datos = json.loads((tmp_path / "resultado_memoria.json").read_text(encoding="utf-8"))
    ids = [d["id"] for d in datos["plan"]["alertas_iniciales"] + datos["plan"]["acciones"]]
    assert ids == sorted(ids) and len(ids) == len(set(ids))
    assert r["modo"] == "memoria"
