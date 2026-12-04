"""Pruebas unitarias — Agente de Prospección y Recomendación Comercial (matrícula 179997).

Se ejecutan sin Neo4j: validan las reglas de los agentes A1–A7 de src/neo4j_179997.py.
    python -m pytest tests/test_179997.py
"""

from src.neo4j_179997 import (
    CLIENTS,
    LEADS,
    a1_score_lead,
    a2_find_duplicates,
    a3_conversion_advice,
    a4_similar_clients,
    a5_recommend,
    a6_best_supplier,
    a7_suggest_credit,
    jaccard,
)

LEAD = {lead["card_code"]: lead for lead in LEADS}


def test_pu01_prospecto_completo_es_hot_con_100_puntos():
    scoring = a1_score_lead(LEAD["BP-L-101"])
    assert scoring["score"] == 100
    assert scoring["level"] == "HOT"


def test_pu02_prospecto_hot_sin_direccion_no_se_convierte():
    lead = LEAD["BP-L-102"]
    scoring = a1_score_lead(lead)
    ready, reason = a3_conversion_advice(lead, scoring, a2_find_duplicates(lead))
    assert scoring["level"] == "HOT"
    assert ready is False
    assert "dirección" in reason


def test_pu03_calificacion_baja_es_warm_y_no_se_convierte():
    lead = LEAD["BP-L-103"]
    scoring = a1_score_lead(lead)
    ready, _ = a3_conversion_advice(lead, scoring, a2_find_duplicates(lead))
    assert scoring["score"] == 45
    assert scoring["level"] == "WARM"
    assert ready is False


def test_pu04_prospecto_con_rfc_de_cliente_es_duplicado():
    lead = LEAD["BP-L-104"]
    duplicate = a2_find_duplicates(lead)
    ready, reason = a3_conversion_advice(lead, a1_score_lead(lead), duplicate)
    assert duplicate == "BP-C-103"
    assert ready is False
    assert "DUPLICADO" in reason


def test_pu05_similitud_de_jaccard():
    assert jaccard({"a", "b", "c", "d"}, {"a", "b", "c", "d", "e"}) == 0.8
    assert jaccard(set(), set()) == 0.0
    vecinos = a4_similar_clients(LEAD["BP-L-101"], k=3)
    assert [v["card_code"] for v in vecinos] == ["BP-C-101", "BP-C-104", "BP-C-102"]
    assert vecinos[0]["sim"] == 0.8


def test_pu06_cliente_inactivo_no_es_vecino():
    inactivos = {c["card_code"] for c in CLIENTS if not c["active"]}
    for lead in LEADS:
        codigos = {v["card_code"] for v in a4_similar_clients(lead, k=10)}
        assert not codigos & inactivos


def test_pu07_proveedor_bloqueado_no_se_recomienda():
    # BP-V-103 entrega MON-27 en 3 días pero está bloqueado para compras.
    assert a6_best_supplier("MON-27")["supplier"] == "BP-V-104"
    assert a6_best_supplier("PC-GAMER-01")["supplier"] == "BP-V-102"
    assert a6_best_supplier("SKU-INEXISTENTE") is None


def test_pu08_recomendacion_y_credito_sugerido():
    lead = LEAD["BP-L-101"]
    recs = a5_recommend(lead, k=3, top=3)
    assert [r["sku"] for r in recs] == ["MON-27", "LAP-EDU-01", "KIT-PERIF"]
    assert recs[0]["via"] == ["BP-C-101", "BP-C-102", "BP-C-104"]
    assert a7_suggest_credit(a4_similar_clients(lead, k=3)) == 2860000
    assert a7_suggest_credit([]) == 0
