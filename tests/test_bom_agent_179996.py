
"""
Pruebas unitarias del agente de disponibilidad BOM.

Matricula: 179996
Proyecto: ERP-simulator
"""

import pytest
from decimal import Decimal
from BOM.IA.bom_agent_179996 import BOMAvailabilityAgent


@pytest.fixture
def agente():
    return BOMAvailabilityAgent()


@pytest.fixture
def bom():
    return {
        "CPU001": 1,
        "RAM001": 2,
        "GPU001": 1
    }


@pytest.fixture
def inventario():
    return {
        "CPU001": {
            "stock": 50,
            "compras": 0,
            "comprometido": 0
        },
        "RAM001": {
            "stock": 200,
            "compras": 0,
            "comprometido": 0
        },
        "GPU001": {
            "stock": 20,
            "compras": 0,
            "comprometido": 0
        }
    }


# PU01: Formula ATP establecida en RN01.
def test_calculo_atp(agente):
    assert agente.calcular_atp(10, 5, 3) == 12


# PU02: Produccion viable.
def test_produccion_viable(agente, bom, inventario):
    resultado = agente.evaluar(
        "PC001", 10, bom, inventario
    )

    assert resultado["decision"] == "VIABLE"
    assert resultado["capacidad_maxima_inmediata"] == 20


# PU03: Produccion no viable.
def test_produccion_no_viable(agente, bom, inventario):
    resultado = agente.evaluar(
        "PC001", 30, bom, inventario
    )

    assert resultado["decision"] == "NO_VIABLE"
    assert resultado["capacidad_maxima_inmediata"] == 20


# PU04: Produccion condicionada por compras.
def test_produccion_condicionada(agente, bom, inventario):
    inventario["GPU001"]["compras"] = 15

    resultado = agente.evaluar(
        "PC001", 30, bom, inventario
    )

    assert resultado["decision"] == "CONDICIONADA"
    assert resultado["capacidad_maxima_atp"] == 35


# PU05: Identificacion del cuello de botella.
def test_cuello_de_botella(agente, bom, inventario):
    resultado = agente.evaluar(
        "PC001", 30, bom, inventario
    )

    assert resultado["cuellos_de_botella"] == ["GPU001"]


# PU06: Calculo de materiales faltantes.
def test_materiales_faltantes(agente, bom, inventario):
    resultado = agente.evaluar(
        "PC001", 30, bom, inventario
    )

    gpu = next(
        material for material in resultado["materiales"]
        if material["sku"] == "GPU001"
    )

    assert gpu["faltante_fisico"] == Decimal("10")
    assert gpu["faltante_atp"] == Decimal("10")
    assert gpu["estado"] == "INSUFICIENTE"


# PU07: Cantidades comprometidas.
def test_stock_comprometido(agente, bom, inventario):
    inventario["GPU001"]["comprometido"] = 5

    resultado = agente.evaluar(
        "PC001", 20, bom, inventario
    )

    assert resultado["capacidad_maxima_inmediata"] == 15
    assert resultado["decision"] == "NO_VIABLE"


# PU08: Datos de inventario incompletos.
def test_datos_incompletos(agente, bom, inventario):
    del inventario["GPU001"]

    resultado = agente.evaluar(
        "PC001", 10, bom, inventario
    )

    assert resultado["decision"] == "INDETERMINADA"
    assert "GPU001" in resultado["datos_incompletos"]
    assert resultado["capacidad_maxima_inmediata"] is None


# PU09: Inventario sin existencias.
def test_stock_cero(agente, bom, inventario):
    inventario["GPU001"]["stock"] = 0

    resultado = agente.evaluar(
        "PC001", 10, bom, inventario
    )

    assert resultado["decision"] == "NO_VIABLE"
    assert resultado["capacidad_maxima_inmediata"] == 0


# PU10: Validacion de demandas incorrectas.
@pytest.mark.parametrize(
    "cantidad",
    [0, -5, 2.5, "abc", None]
)
def test_demanda_invalida(
    agente, bom, inventario, cantidad
):
    with pytest.raises(ValueError):
        agente.evaluar(
            "PC001", cantidad, bom, inventario
        )


# PU11: Producto sin BOM.
def test_bom_vacia(agente, inventario):
    with pytest.raises(ValueError):
        agente.evaluar(
            "PC001", 10, {}, inventario
        )


# PU12: Stock negativo.
def test_stock_negativo(agente, bom, inventario):
    inventario["GPU001"]["stock"] = -10

    with pytest.raises(ValueError):
        agente.evaluar(
            "PC001", 10, bom, inventario
        )


# PU13: Produccion parcial.
def test_recomendacion_produccion_parcial(
    agente, bom, inventario
):
    resultado = agente.evaluar(
        "PC001", 30, bom, inventario
    )

    assert any(
        "producción parcial de 20" in recomendacion
        for recomendacion in resultado["recomendaciones"]
    )


# PU14: Precision de cantidades decimales.
def test_precision_decimal(agente):
    bom = {"MAT001": "0.1"}

    inventario = {
        "MAT001": {
            "stock": "0.3",
            "compras": 0,
            "comprometido": 0
        }
    }

    resultado = agente.evaluar(
        "PT001", 3, bom, inventario
    )

    assert resultado["decision"] == "VIABLE"
    assert resultado["capacidad_maxima_inmediata"] == 3


# PU15: Multiples cuellos de botella.
def test_multiples_cuellos_botella(
    agente, bom, inventario
):
    inventario["CPU001"]["stock"] = 20

    resultado = agente.evaluar(
        "PC001", 30, bom, inventario
    )

    assert set(resultado["cuellos_de_botella"]) == {
        "CPU001", "GPU001"
    }


# PU16: Demanda igual a capacidad maxima.
def test_demanda_limite(agente, bom, inventario):
    resultado = agente.evaluar(
        "PC001", 20, bom, inventario
    )

    assert resultado["decision"] == "VIABLE"
    assert resultado["capacidad_maxima_inmediata"] == 20