from fractions import Fraction

from uom_sourcing.sourcing_selector import SourcingSelector, round_order_qty
from uom_sourcing.uom_converter import UomConverter


def _run(dataset):
    sel = SourcingSelector(dataset, UomConverter(dataset))
    decisions, trace = sel.run()
    return {d.item.code: d for d in decisions}, trace


def test_redondeo_moq_y_multiplo():
    assert round_order_qty(Fraction(48, 10), 1, 1) == 5
    assert round_order_qty(Fraction(74, 10), 2, 2) == 8
    assert round_order_qty(Fraction(3), 10, 5) == 10
    assert round_order_qty(Fraction(31), 10, 5) == 35
    assert round_order_qty(Fraction(220), 25, 25) == 225


def test_solo_articulos_bajo_punto_de_reorden(dataset):
    dec, _ = _run(dataset)
    assert "PSU-750W" not in dec  # 50 > 20
    assert set(dec) == {
        "CPU-R7-7700", "MB-B650", "RAM-DDR5-16", "SSD-NVME-1TB",
        "GPU-RTX4060", "PASTA-TERM", "CABLE-CU-14",
    }


def test_mrv_atiende_primero_al_mas_restringido(dataset):
    dec, trace = _run(dataset)
    assert dec["GPU-RTX4060"].step == 1 and dec["GPU-RTX4060"].domain_size == 0
    assert dec["SSD-NVME-1TB"].step == 2 and dec["SSD-NVME-1TB"].domain_size == 1
    assert "MRV elige GPU-RTX4060" in trace[0]


def test_proveedor_bloqueado_y_lead_time_se_descartan(dataset):
    dec, _ = _run(dataset)
    gpu = dec["GPU-RTX4060"]
    assert gpu.status == "ESCALADO" and gpu.chosen is None
    motivos = {p.vendor: p.reason for p in gpu.pruned}
    assert motivos["V007"].startswith("C1")
    assert motivos["V001"].startswith("C2")


def test_greedy_elige_menor_heuristica(dataset):
    dec, _ = _run(dataset)
    cpu = dec["CPU-R7-7700"]
    assert cpu.chosen.params.vendor == "V001"
    assert cpu.chosen.order_qty == 5
    assert cpu.status == "APROBACION_AUTOMATICA"
    assert cpu.chosen.heuristic == min(c.heuristic for c in cpu.candidates)


def test_preferente_bloqueado_usa_alternativo(dataset):
    mb = _run(dataset)[0]["MB-B650"]
    assert mb.chosen.params.vendor == "V002"
    assert mb.chosen.order_qty == 8  # 7.4 cajas -> multiplo de 2
    assert mb.status == "REQUIERE_REVISION"
    # La tarima de V004 (200 pzas) queda penalizada por sobrecompra
    v004 = next(c for c in mb.candidates if c.params.vendor == "V004")
    assert v004.overbuy_ratio > 4


def test_forward_checking_por_capacidad(dataset):
    """V002 solo acepta 2 ordenes: SSD y MB la consumen, PASTA-TERM pasa a V005."""
    dec, _ = _run(dataset)
    pasta = dec["PASTA-TERM"]
    assert pasta.domain_size == 1
    assert pasta.chosen.params.vendor == "V005"
    assert any(p.vendor == "V002" and p.reason.startswith("C4") for p in pasta.pruned)
    assert pasta.chosen.params.purchase_uom == "OZ" and pasta.chosen.order_qty == 35
    assert pasta.chosen.exact_conversion


def test_sin_restriccion_de_capacidad_pasta_iria_a_v002(dataset):
    dataset.vendors["V002"].capacity_orders = 10
    pasta = _run(dataset)[0]["PASTA-TERM"]
    assert pasta.chosen.params.vendor == "V002"
    assert pasta.chosen.order_qty == 225  # jeringas


def test_cantidad_recibida_cubre_lo_requerido(dataset):
    for d in _run(dataset)[0].values():
        if d.chosen:
            assert d.chosen.received_inventory >= d.required
            assert d.chosen.order_qty >= d.chosen.params.moq
            assert d.chosen.order_qty % d.chosen.params.order_multiple == 0
