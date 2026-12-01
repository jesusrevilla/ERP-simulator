import pytest
from src.pegging_engine import ejecutarPlanReasignacion


def crearEscenarioBase():
    opCritica = {
        "idOPCritica": "OP-200",
        "consumoPorUnidad": 4.0,
        "cantidadAFabricar": 15.0,
        "prioridad": 1,
        "fechaCompromiso": "2026-12-05",
    }
    material = {"id": "MP-50", "stock_fisico": 90.0, "stock_reservado": 80.0}
    reservas = [
        {"id": "OP-100", "estado": "Planeada", "prioridad": 4, "fecha_compromiso": "2026-12-20", "cantidad_reservada": 40.0},
        {"id": "OP-150", "estado": "En Proceso", "prioridad": 3, "fecha_compromiso": "2026-12-08", "cantidad_reservada": 40.0},
    ]
    ocs = [
        {"id": "OC-001", "estado": "Pendiente", "cantidad_pendiente": 150.0, "fecha_estimada_llegada": "2026-12-10"}
    ]
    return opCritica, material, reservas, ocs


def testReasignacionPorPrioridadYOrderSplitting():
    opCritica, material, reservas, ocs = crearEscenarioBase()
    plan = ejecutarPlanReasignacion(opCritica, material, reservas, ocs)

    assert plan["asignadoDesdeStockLibre"] == 10.0
    assert plan["totalReasignado"] == 40.0
    assert plan["faltanteRestante"] == 10.0
    assert plan["estadoPlan"] == "PROPUESTA_ORDER_SPLITTING"
    assert plan["orderSplitting"]["loteInmediatoUnidades"] == 12
    assert plan["orderSplitting"]["lotePendienteUnidades"] == 3.0
    assert plan["accionAprovisionamiento"] == "EXPEDITING_OC"
    assert plan["peggingOC"]["idOC"] == "OC-001"
    assert plan["peggingOC"]["requiereExpediting"] is True


def testProteccionDeOrdenEnProceso():
    opCritica, material, _, ocs = crearEscenarioBase()
    soloEnProceso = [
        {"id": "OP-150", "estado": "En Proceso", "prioridad": 4, "fecha_compromiso": "2026-12-25", "cantidad_reservada": 80.0}
    ]
    plan = ejecutarPlanReasignacion(opCritica, material, soloEnProceso, ocs)

    assert plan["totalReasignado"] == 0.0
    assert plan["reasignaciones"] == []


def testDeteccionConflictoEntreDosOpsCriticas():
    opCritica, material, _, ocs = crearEscenarioBase()
    reservasCriticas = [
        {"id": "OP-199", "estado": "Planeada", "prioridad": 1, "fecha_compromiso": "2026-12-06", "cantidad_reservada": 80.0}
    ]
    plan = ejecutarPlanReasignacion(opCritica, material, reservasCriticas, ocs)

    assert plan["totalReasignado"] == 0.0
    assert plan["alertaConflictoPrioridad"] is True


def testCoberturaTotalSinExpediting():
    opCritica, material, reservas, ocs = crearEscenarioBase()
    opCritica["cantidadAFabricar"] = 10.0
    plan = ejecutarPlanReasignacion(opCritica, material, reservas, ocs)

    assert plan["faltanteRestante"] == 0.0
    assert plan["estadoPlan"] == "CUBIERTA_POR_REASIGNACION"
    assert plan["accionAprovisionamiento"] == "NINGUNA"


def testBloqueoIntegridadStockNegativo():
    opCritica, material, reservas, ocs = crearEscenarioBase()
    material["stock_reservado"] = 120.0
    with pytest.raises(ValueError):
        ejecutarPlanReasignacion(opCritica, material, reservas, ocs)
