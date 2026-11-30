"""Pruebas unitarias de cada regla del sistema experto."""
import calculo
from planificador import construir_estado
from reglas import (R04Reasignar, R05Reprogramar, R06Escalar, demanda_vs_limitante,
                    diagnosticar, regla_aprobacion)


def _estado(esc):
    return construir_estado(esc["periodo"], esc["parametros"], calculo.carga_por_centro(esc),
                            calculo.asignaciones(esc), calculo.alternativas(esc))


def _por_regla(alertas, regla):
    return {a["centro"] for a in alertas if a["regla"] == regla}


def test_r01_detecta_cuellos_de_botella(escenario):
    alertas = diagnosticar(_estado(escenario), "inicial")
    assert _por_regla(alertas, "R01") == {"CT-GRA-01", "CT-ENS-01", "CT-ELE-01"}


def test_r02_detecta_riesgo_entre_85_y_100(escenario):
    escenario["ordenes_produccion"] = [o for o in escenario["ordenes_produccion"] if o["folio"] == "OP-101"]
    escenario["ordenes_produccion"][0]["cantidad"] = 18  # ENS-01: 15 + 90*18 = 1635 / 1920 = 85.2 %
    alertas = diagnosticar(_estado(escenario), "inicial")
    assert _por_regla(alertas, "R02") == {"CT-ENS-01"}
    assert _por_regla(alertas, "R01") == set()


def test_r03_centro_inactivo_con_carga(escenario):
    escenario["hojas_ruta"][0]["operaciones"][2]["centro"] = "CT-GRA-02"
    alertas = diagnosticar(_estado(escenario), "inicial")
    assert _por_regla(alertas, "R03") == {"CT-GRA-02"}


def test_r04_reasigna_a_alterno_activo_y_no_a_inactivo(escenario):
    acts = R04Reasignar().activaciones(_estado(escenario))
    centros = {a.centro for a in acts}
    assert centros == {"CT-ENS-01"}  # GRA-01 solo tiene alterno inactivo; ELE-01 no tiene alterno
    elegida = acts[0].datos
    assert elegida["destino"] == "CT-ENS-02"
    # entre prioridad 2 prefiere la carga que cubre el excedente (OP-102)
    assert elegida["folio"] == "OP-102"


def test_r04_respeta_umbral_de_riesgo_en_el_destino(escenario, parametros):
    escenario["parametros"]["umbral_riesgo"] = 0.30  # ENS-02 ya está al 42.9 %
    assert R04Reasignar().activaciones(_estado(escenario)) == []


def test_r05_solo_reprograma_ordenes_con_holgura_y_prioridad_permitida(escenario):
    acts = R05Reprogramar().activaciones(_estado(escenario))
    folios = {a.datos["folio"] for a in acts}
    assert folios <= {"OP-104", "OP-105"}  # OP-101/102/103 vencen dentro del periodo


def test_r06_escala_cuando_no_hay_otra_salida(escenario):
    estado = _estado(escenario)
    estado.asignaciones = [a for a in estado.asignaciones if a["folio"] in ("OP-101", "OP-103")]
    estado.asignaciones += [{**a, "folio": "OP-200", "prioridad": 1, "fecha_fin": "2026-12-11"}
                            for a in estado.asignaciones if a["folio"] == "OP-101"]
    r04, r05 = R04Reasignar(), R05Reprogramar()
    acts = R06Escalar([r04, r05]).activaciones(estado)
    assert "CT-GRA-01" in {a.centro for a in acts}
    decision = R06Escalar([r04, r05]).ejecutar(estado, next(a for a in acts if a.centro == "CT-GRA-01"))
    assert decision["horas_extra"] > 0
    assert "CT-GRA-01" in estado.escalados


def test_r07_aprobacion_por_costo_y_prioridad(parametros):
    barata = regla_aprobacion({"tipo": "REASIGNACION", "delta_costo_mxn": 100}, parametros)
    cara = regla_aprobacion({"tipo": "REASIGNACION", "delta_costo_mxn": 900}, parametros)
    baja = regla_aprobacion({"tipo": "REPROGRAMACION", "prioridad": 3}, parametros)
    media = regla_aprobacion({"tipo": "REPROGRAMACION", "prioridad": 2}, parametros)
    esc = regla_aprobacion({"tipo": "ESCALAMIENTO"}, parametros)
    assert barata["estado"] == "APROBADA_AUTOMATICA"
    assert (cara["estado"], cara["aprobador"]) == ("REQUIERE_APROBACION", "JEFE_PRODUCCION")
    assert baja["estado"] == "APROBADA_AUTOMATICA"
    assert (media["estado"], media["aprobador"]) == ("REQUIERE_APROBACION", "PLANEADOR_PRODUCCION")
    assert (esc["estado"], esc["severidad"]) == ("ESCALADA", "CRITICA")


def test_r08_demanda_mayor_que_etapa_limitante(escenario):
    alertas = demanda_vs_limitante(calculo.flujo_y_throughput(escenario), calculo.asignaciones(escenario))
    assert [a["centro"] for a in alertas] == ["CT-ENS-01"]
    assert "27 unidades" in alertas[0]["detalle"]
