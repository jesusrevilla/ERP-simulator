"""Pruebas sin servidores del script PostgreSQL -> Neo4j (182735).

Ejecutar desde la raíz del repositorio:
    python -m pytest Business-Partners/182735/tests -q
"""

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "neo4j" / "bp_graph_182735.py"
SNAPSHOT = HERE / "snapshot_bp_182735.json"

# La carpeta "182735" no es un nombre de paquete válido; se carga por ruta.
_spec = importlib.util.spec_from_file_location("bp_graph_182735", SCRIPT)
graph = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(graph)


@pytest.fixture()
def snapshot():
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def test_snapshot_tiene_todas_las_secciones(snapshot):
    assert set(graph.SNAPSHOT_QUERIES) <= set(snapshot)


def test_items_sin_repetir_y_ordenados(snapshot):
    items = graph.collect_items(snapshot)
    assert items == sorted(set(items))
    assert {"CPU-RYZEN7", "SSD-1TB", "PSU-650W"} <= set(items)


def test_plan_empieza_con_constraints_y_reset(snapshot):
    statements = graph.build_statements(snapshot)
    n = len(graph.CONSTRAINTS)
    assert all("CREATE CONSTRAINT" in c for c, _ in statements[:n])
    assert statements[n][0] == graph.RESET
    assert statements[-1][0] == graph.MERGE_PURCHASE_ORDERS


def test_plan_sin_reset(snapshot):
    statements = graph.build_statements(snapshot, reset=False)
    assert graph.RESET not in [c for c, _ in statements]


def test_todas_las_cargas_usan_scope_y_unwind(snapshot):
    for cypher, params in graph.build_statements(snapshot):
        if "UNWIND $rows" in cypher:
            assert params["scope"] == graph.SCOPE
            assert isinstance(params["rows"], list) and params["rows"]


def test_seccion_faltante_lanza_error(snapshot):
    snapshot.pop("certificates")
    with pytest.raises(ValueError, match="certificates"):
        graph.build_statements(snapshot)


def test_conteos_esperados(snapshot):
    expected = graph.expected_counts(snapshot)
    assert expected["DLPartner"] == len(snapshot["partners"])
    assert expected["DLItem"] == len(graph.collect_items(snapshot))


def test_proveedor_bloqueado_viene_marcado(snapshot):
    v003 = next(p for p in snapshot["partners"] if p["card_code"] == "BP-V-003")
    assert v003["blocked_purchases"] is True
    assert v003["can_buy_from"] is False


def test_un_solo_preferente_por_articulo(snapshot):
    preferidos = [r["item_code"] for r in snapshot["supplier_rules"] if r["is_preferred"]]
    assert len(preferidos) == len(set(preferidos))


def test_cli_offline_dry_run(capsys):
    code = graph.main(["--offline-json", str(SNAPSHOT), "--dry-run"])
    assert code == 0
    assert "Plan de carga" in capsys.readouterr().out


def test_archivo_cypher_se_separa_en_8_consultas():
    text = (HERE.parent / "neo4j" / "consultas_182735.cypher").read_text(encoding="utf-8")
    queries = graph.split_cypher_file(text)
    assert len(queries) == 8
    assert all(q.upper().startswith(("MATCH", "OPTIONAL")) for q in queries)


def test_tipos_convertibles():
    from datetime import date
    from decimal import Decimal

    assert graph._to_jsonable(Decimal("10.50")) == 10.5
    assert graph._to_jsonable(date(2026, 11, 27)) == "2026-11-27"
    assert graph._to_jsonable("x") == "x"
