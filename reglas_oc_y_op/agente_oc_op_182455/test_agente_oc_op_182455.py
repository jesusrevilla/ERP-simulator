import pytest

from reglas_oc_y_op.agente_oc_op_182455.agente_oc_op_182455 import (
    AgenteReglasOCOP,
    MaterialERP,
    OrdenCompraERP,
    OrdenProduccionERP,
    ReglaNegocioError,
)


def test_calculo_reorden():
    agente = AgenteReglasOCOP()
    mat = MaterialERP(
        id="GPU-RTX",
        descripcion="Graphics Card RTX",
        stock_fisico=10,
        stock_reservado=4,
        stock_en_transito=1,
        punto_reorden=8,
    )
    resultado = agente.evaluar_reorden(mat)
    assert resultado["sugerir_oc"] is True
    assert resultado["accion"] == "RECOMENDACION"
    assert resultado["cantidad_sugerida"] == 1.0


def test_consumo_forecast_sin_duplicar():
    agente = AgenteReglasOCOP()
    assert agente.calcular_demanda_bruta(100, 40) == 100
    assert agente.calcular_demanda_neta(100, 40, 25) == 75


def test_explosion_bom():
    agente = AgenteReglasOCOP()
    bom = {"CPU-R7": 1.0, "RAM-16G": 2.0, "SSD-1TB": 1.0}
    explosion = agente.explosion_bom(10, bom)
    assert explosion == {"CPU-R7": 10.0, "RAM-16G": 20.0, "SSD-1TB": 10.0}


def test_validacion_pago_oc_requiere_recepcion():
    agente = AgenteReglasOCOP()
    oc_pendiente = OrdenCompraERP(
        id="OC-10",
        proveedor_id="PROV-1",
        proveedor_activo=True,
        estado="Pendiente",
        recibida=False,
        items=[{"cantidad": 5, "precio_unitario": 200}],
    )
    res_rechazo = agente.validar_pago_oc(oc_pendiente)
    assert res_rechazo["autorizado"] is False
    assert res_rechazo["accion"] == "ALERTA"

    oc_recibida = OrdenCompraERP(
        id="OC-10",
        proveedor_id="PROV-1",
        proveedor_activo=True,
        estado="Recibida",
        recibida=True,
        items=[{"cantidad": 5, "precio_unitario": 200}],
    )
    res_ok = agente.validar_pago_oc(oc_recibida)
    assert res_ok["autorizado"] is True
    assert res_ok["accion"] == "APROBACION"


def test_reserva_materiales_al_iniciar_op_y_bloqueo_sin_stock():
    agente = AgenteReglasOCOP()
    materiales = {
        "CPU-R7": MaterialERP(id="CPU-R7", descripcion="CPU Ryzen 7", stock_fisico=6),
    }
    op_ok = OrdenProduccionERP(
        id="OP-20",
        producto_id="PC-GAMING",
        cantidad=4,
        estado="Planeada",
        componentes={"CPU-R7": 1.0},
    )
    res_ok = agente.evaluar_liberacion_op(op_ok, materiales)
    assert res_ok["puede_iniciar"] is True
    assert op_ok.estado == "En Proceso"
    assert materiales["CPU-R7"].stock_fisico == 2.0
    assert materiales["CPU-R7"].stock_reservado == 4.0

    op_sin_stock = OrdenProduccionERP(
        id="OP-21",
        producto_id="PC-GAMING",
        cantidad=5,
        estado="Planeada",
        componentes={"CPU-R7": 1.0},
    )
    res_bloqueo = agente.evaluar_liberacion_op(op_sin_stock, materiales)
    assert res_bloqueo["puede_iniciar"] is False
    assert res_bloqueo["accion"] == "ALERTA"
    assert op_sin_stock.estado == "Planeada"


def test_valores_negativos_lanza_error():
    agente = AgenteReglasOCOP()
    with pytest.raises(ReglaNegocioError):
        agente.calcular_demanda_bruta(-10, 20)
    with pytest.raises(ReglaNegocioError):
        agente.explosion_bom(0, {"CPU-R7": 1.0})