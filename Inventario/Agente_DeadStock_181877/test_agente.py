"""
Pruebas del Agente de Inventario Inmovilizado (Dead Stock) - Matrícula 181877
Ejecutar con:  pytest -v
"""

import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agente import (  # noqa: E402
    ACTIVO, INMOVILIZADO, LENTO, OBSOLETO,
    RegistroInventario, capital_inmovilizado, clasificar,
    datos_demo, dias_sin_movimiento, ejecutar_agente, evaluar,
)

HOY = date(2026, 12, 1)


def hace(dias: int) -> date:
    return HOY - timedelta(days=dias)


def acciones(evaluacion):
    return [d.accion for d in evaluacion.decisiones]


# ------------------------- Pruebas unitarias -------------------------

def test_pu01_articulo_45_dias_es_activo():
    dias = dias_sin_movimiento(hace(45), hace(100), HOY)
    assert dias == 45
    assert clasificar(dias) == ACTIVO


def test_pu02_articulo_200_dias_es_inmovilizado():
    dias = dias_sin_movimiento(hace(200), hace(300), HOY)
    assert dias == 200
    assert clasificar(dias) == INMOVILIZADO


def test_pu03_capital_inmovilizado():
    assert capital_inmovilizado(20, 150) == 3000.00


def test_limites_de_clasificacion():
    assert clasificar(90) == ACTIVO
    assert clasificar(91) == LENTO
    assert clasificar(180) == LENTO
    assert clasificar(181) == INMOVILIZADO
    assert clasificar(365) == INMOVILIZADO
    assert clasificar(366) == OBSOLETO


def test_sin_salidas_usa_primera_entrada():
    assert dias_sin_movimiento(None, hace(500), HOY) == 500


# ------------------------- Pruebas funcionales -------------------------

def test_pf01_obsoleto_con_orden_abierta_se_marca_para_revision():
    reg = RegistroInventario("X1", "Prueba", "ALM-CEN", 5, 100.0,
                             ultima_salida=hace(400), ordenes_abiertas=["OC-9"])
    ev = evaluar(reg, HOY)
    assert ev.categoria == OBSOLETO
    assert "REVISAR_OC" in acciones(ev)
    assert "LIQUIDAR" in acciones(ev)


def test_pf02_capital_mayor_al_umbral_escala_a_finanzas():
    reg = RegistroInventario("X2", "Prueba", "ALM-CEN", 100, 500.0, ultima_salida=hace(250))
    ev = evaluar(reg, HOY)
    assert ev.capital == 50_000.00
    assert "ESCALAR_FINANZAS" in acciones(ev)


def test_activo_no_genera_decisiones_aunque_tenga_orden_abierta():
    reg = RegistroInventario("X3", "Prueba", "ALM-CEN", 10, 10.0,
                             ultima_salida=hace(5), ordenes_abiertas=["OC-1"])
    assert evaluar(reg, HOY).decisiones == []


def test_inmovilizado_con_demanda_en_otro_almacen_se_transfiere():
    reg = RegistroInventario("X4", "Prueba", "ALM-CEN", 10, 10.0,
                             ultima_salida=hace(200), almacenes_con_demanda=["ALM-NTE"])
    assert "TRANSFERIR" in acciones(evaluar(reg, HOY))


def test_inmovilizado_sin_demanda_se_liquida():
    reg = RegistroInventario("X5", "Prueba", "ALM-CEN", 10, 10.0, ultima_salida=hace(200))
    ev = evaluar(reg, HOY)
    assert "LIQUIDAR" in acciones(ev)
    assert "TRANSFERIR" not in acciones(ev)


def test_escenario_demo_completo():
    evaluaciones = ejecutar_agente(datos_demo(HOY), HOY)
    categorias = {(e.registro.item_code, e.registro.almacen): e.categoria for e in evaluaciones}
    assert categorias[("A001", "ALM-CEN")] == ACTIVO
    assert categorias[("A002", "ALM-CEN")] == LENTO
    assert categorias[("A003", "ALM-CEN")] == INMOVILIZADO
    assert categorias[("A005", "ALM-CEN")] == OBSOLETO
    capital = sum(e.capital for e in evaluaciones if e.categoria in (INMOVILIZADO, OBSOLETO))
    assert capital == 113_650.00
