from fractions import Fraction

from uom_sourcing.uom_converter import UomConverter, fmt


def test_conversion_multinivel_tarima_a_piezas(dataset):
    res = UomConverter(dataset).convert("RAM-DDR5-16", Fraction(3), "TARIMA", "PZA")
    assert res.ok
    assert res.result == 1500
    assert res.path.units == ["TARIMA", "CAJA", "PZA"]
    assert res.path.exact


def test_equivalencias_son_propias_del_articulo(dataset):
    conv = UomConverter(dataset)
    # Una caja de CPU tiene 10 piezas, una de GPU tiene 4
    assert conv.convert("CPU-R7-7700", Fraction(1), "CAJA", "PZA").result == 10
    assert conv.convert("GPU-RTX4060", Fraction(1), "CAJA", "PZA").result == 4
    # PSU no define CAJA: no debe usar la equivalencia de otro articulo
    assert not conv.convert("PSU-750W", Fraction(1), "CAJA", "PZA").ok


def test_bfs_minimiza_saltos_pero_astar_prefiere_ruta_exacta(dataset):
    conv = UomConverter(dataset)
    bfs = conv.find_path("PASTA-TERM", "G", "OZ", "bfs")
    ast = conv.find_path("PASTA-TERM", "G", "OZ", "astar")
    assert bfs.units == ["G", "OZ"] and not bfs.exact
    assert ast.units == ["G", "KG", "LB", "OZ"] and ast.exact
    assert ast.cost < bfs.cost  # 3 < 1 + penalizacion


def test_astar_resultado_exacto_vs_factor_redondeado(dataset):
    conv = UomConverter(dataset)
    exact = conv.convert("PASTA-TERM", Fraction(500), "G", "OZ", "astar")
    approx = conv.convert("PASTA-TERM", Fraction(500), "G", "OZ", "bfs")
    assert exact.result == Fraction(500, 1000) / Fraction("0.45359237") * 16
    assert fmt(approx.result) == "17.637"
    assert any("APROXIMADA" in w for w in approx.warnings)
    assert not exact.warnings


def test_bloqueo_dimension_incompatible(dataset):
    res = UomConverter(dataset).convert("RAM-DDR5-16", Fraction(2), "PZA", "KG")
    assert not res.ok
    assert res.reason.startswith("DIMENSION_INCOMPATIBLE")


def test_equivalencia_no_autorizada_es_rechazada(dataset):
    conv = UomConverter(dataset)
    rejected = [(c.from_uom, c.to_uom, c.scope) for c, _ in conv.graph.rejected]
    assert ("CAJA", "KG", "SSD-NVME-1TB") in rejected
    res = conv.convert("SSD-NVME-1TB", Fraction(1), "CAJA", "KG")
    assert not res.ok and "rechazada" in res.reason


def test_conversion_entre_dimensiones_autorizada(dataset):
    conv = UomConverter(dataset)
    res = conv.convert("PASTA-TERM", Fraction(10), "JERINGA", "KG")
    assert res.ok and res.result == Fraction(4, 100)
    res2 = conv.convert("CABLE-CU-14", Fraction(2), "BOBINA", "M")
    assert res2.ok and res2.result == Fraction("609.6")


def test_advertencia_cantidad_no_entera(dataset):
    res = UomConverter(dataset).convert("CPU-R7-7700", Fraction(7), "PZA", "CAJA")
    assert res.ok and res.result == Fraction(7, 10)
    assert any("NO_ENTERA" in w for w in res.warnings)


def test_ida_y_vuelta_es_exacta(dataset):
    conv = UomConverter(dataset)
    ida = conv.convert("CABLE-CU-14", Fraction(750), "M", "BOBINA")
    vuelta = conv.convert("CABLE-CU-14", ida.result, "BOBINA", "M")
    assert vuelta.result == 750


def test_misma_unidad(dataset):
    res = UomConverter(dataset).convert("CABLE-CU-14", Fraction(5), "M", "M")
    assert res.ok and res.result == 5 and res.path.hops == 0


def test_unidad_inexistente(dataset):
    res = UomConverter(dataset).convert("RAM-DDR5-16", Fraction(1), "XYZ", "PZA")
    assert not res.ok and "no existe" in res.reason
