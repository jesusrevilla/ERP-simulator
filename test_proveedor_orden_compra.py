import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proveedor import Proveedor, elegir_proveedor  # noqa: E402
from orden_compra import OrdenCompra, agrupar_por_proveedor  # noqa: E402


def nuevo_proveedor(**cambios):
    datos = dict(
        codigo="V001", nombre="Kingston México", activo=True, bloqueado=False,
        lead_time=7, moq=100, multiplo_lote=50, precio_unitario=1450.0,
        preferente=False, acuerdo_marco=None,
    )
    datos.update(cambios)
    return Proveedor(**datos)


# ---------- Proveedor ----------

def test_proveedor_bloqueado_o_inactivo_no_es_valido():
    assert nuevo_proveedor().es_valido_mrp()
    assert not nuevo_proveedor(bloqueado=True).es_valido_mrp()
    assert not nuevo_proveedor(activo=False).es_valido_mrp()


@pytest.mark.parametrize("necesidad, esperado", [
    (0, 0),       # sin necesidad no se ordena
    (-5, 0),
    (40, 100),    # se sube al MOQ
    (130, 150),   # se redondea al múltiplo de 50
    (500, 500),   # ya es múltiplo
])
def test_cantidad_a_ordenar_respeta_moq_y_multiplo(necesidad, esperado):
    assert nuevo_proveedor().cantidad_a_ordenar(necesidad) == esperado


def test_fecha_pedido_resta_lead_time():
    assert nuevo_proveedor().fecha_pedido(date(2026, 12, 15)) == date(2026, 12, 8)


def test_elegir_proveedor_prioriza_preferente_valido():
    rapido = nuevo_proveedor(codigo="V002", lead_time=2)
    preferente = nuevo_proveedor(codigo="V001", preferente=True)
    preferente_bloqueado = nuevo_proveedor(codigo="V003", preferente=True, bloqueado=True)

    assert elegir_proveedor([rapido, preferente, preferente_bloqueado]).codigo == "V001"


def test_elegir_proveedor_sin_preferente_usa_menor_lead_time():
    a = nuevo_proveedor(codigo="V001", lead_time=7)
    b = nuevo_proveedor(codigo="V002", lead_time=3)
    assert elegir_proveedor([a, b]).codigo == "V002"


def test_elegir_proveedor_sin_validos_regresa_none():
    assert elegir_proveedor([nuevo_proveedor(bloqueado=True)]) is None


# ---------- Orden de compra ----------

def test_orden_desde_necesidad_aplica_lot_sizing_y_fechas():
    orden = OrdenCompra.desde_necesidad(
        "OC-1", nuevo_proveedor(), "RAM 16GB DDR5", 580, date(2026, 12, 15)
    )
    assert orden.cantidad == 600
    assert orden.fecha_pedido == date(2026, 12, 8)
    assert orden.estado == "Planeada"
    assert orden.total() == 600 * 1450.0


def test_orden_sin_necesidad_no_se_crea():
    assert OrdenCompra.desde_necesidad(
        "OC-1", nuevo_proveedor(), "RAM", 0, date(2026, 12, 15)
    ) is None


def test_no_se_crea_orden_con_proveedor_bloqueado():
    with pytest.raises(ValueError):
        OrdenCompra("OC-1", nuevo_proveedor(bloqueado=True), "RAM", 100, date(2026, 12, 15))


def test_no_se_crea_orden_con_cantidad_cero():
    with pytest.raises(ValueError):
        OrdenCompra("OC-1", nuevo_proveedor(), "RAM", 0, date(2026, 12, 15))


def test_orden_hereda_precio_y_acuerdo_al_crearse():
    proveedor = nuevo_proveedor(acuerdo_marco="AM-2026-01")
    orden = OrdenCompra("OC-1", proveedor, "RAM", 100, date(2026, 12, 15))

    proveedor.precio_unitario = 9999.0  # cambio posterior de precio

    assert orden.acuerdo_marco == "AM-2026-01"
    assert orden.precio_unitario == 1450.0


def test_flujo_de_estados_valido():
    orden = OrdenCompra("OC-1", nuevo_proveedor(), "RAM", 100, date(2026, 12, 15))
    orden.liberar()
    orden.recibir()
    assert orden.estado == "Recibida"


def test_no_se_puede_recibir_sin_liberar():
    orden = OrdenCompra("OC-1", nuevo_proveedor(), "RAM", 100, date(2026, 12, 15))
    with pytest.raises(ValueError):
        orden.recibir()


def test_no_se_libera_si_el_proveedor_se_bloqueo_despues():
    proveedor = nuevo_proveedor()
    orden = OrdenCompra("OC-1", proveedor, "RAM", 100, date(2026, 12, 15))
    proveedor.bloqueado = True
    with pytest.raises(ValueError):
        orden.liberar()


def test_orden_atrasada():
    orden = OrdenCompra("OC-1", nuevo_proveedor(), "RAM", 100, date(2026, 12, 15))
    assert orden.esta_atrasada(hoy=date(2026, 12, 10))
    assert not orden.esta_atrasada(hoy=date(2026, 12, 1))


def test_agrupar_por_proveedor():
    v1, v2 = nuevo_proveedor(codigo="V001"), nuevo_proveedor(codigo="V002")
    ordenes = [
        OrdenCompra("OC-1", v1, "RAM", 100, date(2026, 12, 15)),
        OrdenCompra("OC-2", v2, "SSD", 100, date(2026, 12, 15)),
        OrdenCompra("OC-3", v1, "CPU", 100, date(2026, 12, 15)),
    ]
    grupos = agrupar_por_proveedor(ordenes)
    assert [o.numero for o in grupos["V001"]] == ["OC-1", "OC-3"]
    assert [o.numero for o in grupos["V002"]] == ["OC-2"]
