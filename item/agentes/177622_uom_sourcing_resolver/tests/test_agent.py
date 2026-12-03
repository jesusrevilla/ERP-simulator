import json
import os
import re
from pathlib import Path

import pytest

from uom_sourcing.agent import UomSourcingAgent
from uom_sourcing.cli import main, render_markdown
from uom_sourcing.repository import dataset_from_dict

BASE = Path(__file__).resolve().parent.parent


def test_ciclo_completo_genera_todas_las_acciones(dataset):
    rep = UomSourcingAgent(dataset).run()
    s = rep.summary()
    assert s == {
        "ALERTA": 4,
        "BLOQUEO": 2,
        "ESCALAMIENTO": 1,
        "RECOMENDACION": 3,
        "APROBACION_AUTOMATICA": 3,
    }
    assert len(rep.conversions) == 7
    assert len(rep.recommendations) == 6


def test_alerta_preferente_bloqueado(dataset):
    rep = UomSourcingAgent(dataset).run()
    msgs = [a["message"] for a in rep.actions if a["type"] == "ALERTA"]
    assert any("V003" in m and "MB-B650" in m for m in msgs)
    assert any("V007" in m and "GPU-RTX4060" in m for m in msgs)


def test_comparacion_bfs_astar_en_reporte(dataset):
    rep = UomSourcingAgent(dataset).run()
    req2 = next(c for c in rep.algorithm_comparison if c["id"] == "REQ-02")
    assert req2["bfs_saltos"] == 1 and req2["bfs_exacta"] is False
    assert req2["astar_saltos"] == 3 and req2["astar_exacta"] is True


def test_reporte_serializable_y_markdown(dataset):
    rep = UomSourcingAgent(dataset).run()
    json.dumps(rep.to_dict(), ensure_ascii=False)
    md = render_markdown(rep, "JSON")
    assert "MRV" in md and "ESCALAMIENTO" in md


def test_dataset_desde_filas_tipo_neo4j(raw):
    """Neo4jRepository.load() regresa filas con las mismas llaves que el JSON."""
    ds = dataset_from_dict(raw)
    assert len(ds.units) == 12 and len(ds.items) == 8 and len(ds.vendors) == 7


def test_cli_run_json(tmp_path):
    assert main(["run", "--source", "json", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "reporte_json.json").exists()
    assert (tmp_path / "reporte_json.md").exists()
    assert main(["run", "--source", "json", "--out", str(tmp_path), "--fail-on-escalation"]) == 2


def test_cli_convert(capsys):
    assert main(["convert", "--item", "RAM-DDR5-16", "--qty", "3", "--from", "TARIMA", "--to", "PZA"]) == 0
    assert '"resultado": "1500"' in capsys.readouterr().out
    assert main(["convert", "--item", "RAM-DDR5-16", "--qty", "2", "--from", "PZA", "--to", "KG"]) == 1


def test_seed_cypher_sincronizado_con_json(raw):
    text = (BASE / "cypher" / "02_seed.cypher").read_text(encoding="utf-8")
    assert len(re.findall(r"MERGE \(u:Unit", text)) == len(raw["units"])
    assert len(re.findall(r"CONVERTS_TO", text)) == len(raw["conversions"])
    assert len(re.findall(r"MERGE \(i\)-\[s:SUPPLIED_BY\]", text)) == len(raw["itemVendorParams"])


def test_consultas_cypher_parseables():
    import sys
    sys.path.insert(0, str(BASE / "scripts"))
    from ejecutar_consultas import parse_queries

    qs = parse_queries((BASE / "cypher" / "03_consultas.cypher").read_text(encoding="utf-8"))
    assert len(qs) == 10
    assert all(q.strip().upper().startswith("MATCH") for _, q in qs)


@pytest.mark.skipif(not os.getenv("NEO4J_URI"), reason="Requiere Neo4j (se ejecuta en GitHub Actions)")
def test_integracion_neo4j_mismo_resultado_que_json(dataset, raw):
    from uom_sourcing.repository import Neo4jRepository

    neo = Neo4jRepository(os.environ["NEO4J_URI"], os.getenv("NEO4J_USER", "neo4j"),
                          os.getenv("NEO4J_PASSWORD", "password"))
    try:
        neo.reset()
        neo.seed(raw)
        ds_neo = neo.load()
        rep_neo = UomSourcingAgent(ds_neo).run()
        rep_json = UomSourcingAgent(dataset).run()
        assert rep_neo.summary() == rep_json.summary()
        assert [r["vendor"] for r in rep_neo.recommendations] == [r["vendor"] for r in rep_json.recommendations]
        neo.write_results(rep_neo.run_id, rep_neo.actions, rep_neo.recommendations)
        n = neo.query("MATCH (d:AgentDecision {runId: $r}) RETURN count(d) AS n", r=rep_neo.run_id)[0]["n"]
        assert n == len(rep_neo.actions)
    finally:
        neo.close()
