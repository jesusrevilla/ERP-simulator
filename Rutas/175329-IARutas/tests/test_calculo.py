"""Pruebas del cálculo de referencia (mismas tablas que las consultas Cypher)."""
import calculo


def test_capacidad_descuenta_mantenimiento_y_centro_inactivo(escenario):
    centros = {c["codigo"]: c for c in escenario["centros_trabajo"]}
    p = escenario["periodo"]
    assert calculo.capacidad_min(centros["CT-ENS-01"], p) == 8 * 60 * 5 - 480
    assert calculo.capacidad_min(centros["CT-ELE-01"], p) == 6 * 60 * 5 - 120
    assert calculo.capacidad_min(centros["CT-GRA-02"], p) == 0


def test_solo_ordenes_activas_del_periodo(escenario):
    folios = {a["folio"] for a in calculo.asignaciones(escenario)}
    assert "OP-099" not in folios  # CERRADA y fuera del periodo
    assert folios == {"OP-101", "OP-102", "OP-103", "OP-104", "OP-105"}


def test_minutos_por_asignacion_preparacion_mas_ejecucion_por_cantidad(escenario):
    fila = next(a for a in calculo.asignaciones(escenario)
                if a["folio"] == "OP-101" and a["secuencia"] == 1)
    assert fila["minutos"] == 15 + 90 * 12


def test_carga_y_utilizacion_por_centro(escenario):
    carga = {c["centro"]: c for c in calculo.carga_por_centro(escenario)}
    assert carga["CT-ENS-01"]["carga_min"] == 2475
    assert carga["CT-ENS-01"]["utilizacion"] == round(2475 / 1920, 4)
    assert carga["CT-GRA-02"]["utilizacion"] is None
    # ordenado de mayor a menor utilización, inactivos al final
    assert [c["centro"] for c in calculo.carga_por_centro(escenario)][0] == "CT-GRA-01"


def test_alternativas_registran_si_el_alterno_esta_activo(escenario):
    alts = calculo.alternativas(escenario)
    gra = [a for a in alts if a["centro_alterno"] == "CT-GRA-02"]
    assert gra and all(not a["alterno_activo"] for a in gra)


def test_etapa_limitante_por_ruta(escenario):
    flujo = {f["ruta"]: f for f in calculo.flujo_y_throughput(escenario)}
    gaming = flujo["RUTA-GAMING-PC"]
    assert gaming["flujo_unitario_min"] == 210  # 90 + 60 + 60, igual que la ruta del equipo
    assert gaming["centro_limitante"] == "CT-ENS-01"
    assert gaming["unidades_max_periodo"] == (1920 - 15) // 90
