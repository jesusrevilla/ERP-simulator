from pathlib import Path
import importlib.util
import json
import sys
import pytest

_MODULE_PATH = Path(__file__).resolve().parent.parent / "AR&AP" / "agente_priorizacion_183368.py"
_SPEC = importlib.util.spec_from_file_location("agente_priorizacion_183368", _MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MOD
_SPEC.loader.exec_module(_MOD)

AgentePriorizacionCobranza = _MOD.AgentePriorizacionCobranza
CarteraTipo = _MOD.CarteraTipo
FacturaERP = _MOD.FacturaERP


def test_adeudo_alto_y_muy_vencido_supera_saldo_pequeno_o_reciente():
    agente = AgentePriorizacionCobranza()
    facturas = [
        FacturaERP(
            factura_id="FAC-REC-1",
            contraparte_id="CLI-01",
            contraparte_nombre="Cliente Reciente",
            saldo_pendiente=80_000.0,
            dias_de_atraso=3,  # impacto = 240,000
        ),
        FacturaERP(
            factura_id="FAC-PEQ-2",
            contraparte_id="CLI-02",
            contraparte_nombre="Cliente Saldo Bajo",
            saldo_pendiente=2_500.0,
            dias_de_atraso=45,  # impacto = 112,500
        ),
        FacturaERP(
            factura_id="FAC-CRIT-3",
            contraparte_id="CLI-03",
            contraparte_nombre="Cliente Mayor Impacto",
            saldo_pendiente=45_000.0,
            dias_de_atraso=75, 
        ),
    ]

    resultado = agente.priorizar(facturas)
    ids_ordenados = [item.factura.factura_id for item in resultado]

    assert ids_ordenados == ["FAC-CRIT-3", "FAC-REC-1", "FAC-PEQ-2"]
    assert resultado[0].puntaje_impacto == 3_375_000.0
    assert resultado[0].alertas


def test_escalamiento_por_atraso_extremo_o_datos_incompletos():
    agente = AgentePriorizacionCobranza()
    facturas = [
        FacturaERP(
            factura_id="FAC-EXT",
            contraparte_id="CLI-09",
            contraparte_nombre="Cliente 200 días",
            saldo_pendiente=20_000.0,
            dias_de_atraso=200,
            datos_incompletos=True,
        ),
    ]

    propuesta = agente.generar_propuesta(facturas)
    assert propuesta["requiere_confirmacion_usuario"] is True
    assert propuesta["total_escalamientos"] == 1
    assert len(propuesta["ranking"][0]["escalamientos"]) >= 2


def test_confirmacion_y_bitacora(tmp_path: Path):
    agente = AgentePriorizacionCobranza()
    facturas = [
        FacturaERP(
            factura_id="FAC-10",
            contraparte_id="CLI-10",
            contraparte_nombre="Alpha Corp",
            saldo_pendiente=15_000.0,
            dias_de_atraso=30,
            cartera=CarteraTipo.AR,
        )
    ]
    propuesta = agente.generar_propuesta(facturas)

    with pytest.raises(ValueError):
        agente.confirmar_y_registrar_bitacora(
            propuesta, confirmado_por_usuario=False, ruta_bitacora=tmp_path / "bitacora.jsonl"
        )

    bitacora_file = tmp_path / "bitacora.jsonl"
    agente.confirmar_y_registrar_bitacora(
        propuesta, confirmado_por_usuario=True, ruta_bitacora=bitacora_file, usuario="183368"
    )

    lineas = bitacora_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lineas) == 1
    payload = json.loads(lineas[0])
    assert payload["usuario"] == "183368"
    assert payload["estado_confirmacion"] == "CONFIRMADO"