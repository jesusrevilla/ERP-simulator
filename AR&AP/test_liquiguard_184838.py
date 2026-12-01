from decimal import Decimal
from datetime import date
from liquiguard_agent import LiquiGuardAgent

def test_validacion_cfdi_valido_e_invalido():
    agente = LiquiGuardAgent(saldo_caja=Decimal("100000.00"))
    xml_ok = '<Comprobante UUID="UUID-999" EstatusSAT="Vigente" SubTotal="1000.00" IVA="160.00" Total="1160.00" />'
    xml_mal = '<Comprobante UUID="UUID-000" EstatusSAT="Cancelado" SubTotal="1000.00" IVA="160.00" Total="1160.00" />'
    
    assert agente.validar_cfdi_xml(xml_ok)["aprobado"] is True
    assert agente.validar_cfdi_xml(xml_mal)["aprobado"] is False

def test_programacion_tesoreria_prioriza_descuento():
    agente = LiquiGuardAgent(saldo_caja=Decimal("30000.00"))
    facturas = [
        {"folio": "F1", "monto": "20000.00", "descuento_pronto_pago": 0.0, "fecha_vencimiento": date(2026, 12, 2)},
        {"folio": "F2", "monto": "20000.00", "descuento_pronto_pago": 0.05, "fecha_vencimiento": date(2026, 12, 15)},
    ]
    res = agente.programar_pagos_ap(facturas)
    assert len(res["pagos_programados"]) == 1
    assert res["pagos_programados"][0]["folio"] == "F2"

def test_conciliacion_semantica_y_cobranza():
    agente = LiquiGuardAgent(saldo_caja=Decimal("10000.00"))
    match = agente.conciliar_deposito_bancario(
        "Transferencia Cliente Alfa FAC-50", Decimal("5000.00"),
        [{"folio": "FAC-50", "cliente": "Cliente Alfa", "saldo": "5000.00"}]
    )
    assert match["conciliado"] is True

    alertas = agente.evaluar_cobranza_preventiva(
        [{"folio": "FAC-50", "cliente": "Cliente Alfa", "vencimiento": date(2026, 12, 4)}],
        fecha_actual=date(2026, 12, 1)
    )
    assert alertas[0]["accion"] == "ALERTA_URGENTE_3D"