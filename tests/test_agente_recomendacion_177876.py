from copy import deepcopy
from datetime import datetime, timezone

import pytest

from reglas_oc_y_op.agente_proveedores_177876.agente import (
    AgentInputError,
    SupplierAlternativeAgent,
    recommend_supplier,
)


NOW = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)


def candidate(**overrides):
    data = {
        "supplier_code": "BP-V-001",
        "card_code": "BP-V-001",
        "mapping_confirmed": True,
        "mapping_source": "tests:fixture",
        "material_code": "GPU001",
        "bp_type": "V",
        "active": True,
        "blocked_scopes": [],
        "homologated": True,
        "lead_time_days": 4,
        "moq": 10,
        "order_multiple": 5,
        "preferred": False,
        "unit_price": 2500.0,
        "performance_score": 90.0,
        "available": True,
    }
    data.update(overrides)
    return data


def recommend(suppliers, *, required_quantity=13, **kwargs):
    return recommend_supplier(
        "GPU001",
        required_quantity,
        suppliers,
        correlation_id="CORR-177876-001",
        now=NOW,
        **kwargs,
    )


def test_recommends_only_active_homologated_vendor_not_blocked_for_purchases():
    blocked = candidate(supplier_code="BP-V-002", card_code="BP-V-002", blocked_scopes=["PURCHASES"])
    inactive = candidate(supplier_code="BP-V-003", card_code="BP-V-003", active=False)
    not_homologated = candidate(supplier_code="BP-V-004", card_code="BP-V-004", homologated=False)
    valid = candidate(supplier_code="BP-V-005", card_code="BP-V-005")

    result = recommend([blocked, inactive, not_homologated, valid])

    assert result["status"] == "RECOMMENDED"
    assert result["recommendedSupplierCode"] == "BP-V-005"
    rejected_codes = {item["supplierCode"] for item in result["rejectedSuppliers"]}
    assert rejected_codes == {"BP-V-002", "BP-V-003", "BP-V-004"}


def test_requires_explicit_homologation_and_purchase_block_status():
    missing_homologation = candidate(supplier_code="BP-V-002", card_code="BP-V-002")
    missing_homologation["homologated"] = None
    missing_block_status = candidate(supplier_code="BP-V-003", card_code="BP-V-003")
    missing_block_status.pop("blocked_scopes")

    result = recommend([missing_homologation, missing_block_status])

    assert result["status"] == "NO_ALTERNATIVE"
    assert "HOMOLOGATION_NOT_CONFIRMED" in result["rejectedSuppliers"][0]["reasonCodes"]
    assert "PURCHASE_BLOCK_STATUS_UNKNOWN" in result["rejectedSuppliers"][1]["reasonCodes"]


def test_explicit_mapping_allows_different_supplier_and_card_codes():
    result = recommend([
        candidate(
            supplier_code="SUP-ALT-009",
            card_code="BP-V-009",
        )
    ])

    assert result["status"] == "RECOMMENDED"
    assert result["recommendedSupplierCode"] == "SUP-ALT-009"
    assert result["alternatives"][0]["cardCode"] == "BP-V-009"
    assert result["alternatives"][0]["mappingSource"] == "tests:fixture"


def test_unconfirmed_supplier_mapping_is_rejected():
    result = recommend([
        candidate(
            supplier_code="SUP-ALT-009",
            card_code="BP-V-009",
            mapping_confirmed=False,
        )
    ])

    assert result["status"] == "NO_ALTERNATIVE"
    assert "SUPPLIER_MAPPING_NOT_CONFIRMED" in (
        result["rejectedSuppliers"][0]["reasonCodes"]
    )


def test_material_must_be_covered_by_supplier_rule():
    result = recommend([candidate(material_code="RAM001")])

    assert result["status"] == "NO_ALTERNATIVE"
    assert "MATERIAL_NOT_COVERED" in result["rejectedSuppliers"][0]["reasonCodes"]


def test_adjusts_quantity_using_moq_and_order_multiple():
    result = recommend([candidate(moq=10, order_multiple=6)])

    assert result["suggestedPurchaseQuantity"] == 18
    assert result["alternatives"][0]["suggestedQuantity"] == 18


def test_ranks_by_lead_time_then_price_then_performance():
    slower_but_cheaper = candidate(
        supplier_code="BP-V-002", card_code="BP-V-002", lead_time_days=5, unit_price=1000
    )
    fastest = candidate(
        supplier_code="BP-V-003", card_code="BP-V-003", lead_time_days=2, unit_price=3000
    )
    same_time_better_price = candidate(
        supplier_code="BP-V-004", card_code="BP-V-004", lead_time_days=2, unit_price=2800
    )

    result = recommend([slower_but_cheaper, fastest, same_time_better_price])

    assert [item["supplierCode"] for item in result["alternatives"]] == [
        "BP-V-004", "BP-V-003", "BP-V-002"
    ]


def test_performance_breaks_tie_when_price_is_equal():
    lower_performance = candidate(
        supplier_code="BP-V-002", card_code="BP-V-002", performance_score=80
    )
    higher_performance = candidate(
        supplier_code="BP-V-003", card_code="BP-V-003", performance_score=96
    )

    result = recommend([lower_performance, higher_performance])

    assert result["recommendedSupplierCode"] == "BP-V-003"


def test_rejects_supplier_that_cannot_meet_required_window():
    too_slow = candidate(lead_time_days=8)
    acceptable = candidate(supplier_code="BP-V-002", card_code="BP-V-002", lead_time_days=3)

    result = recommend([too_slow, acceptable], required_by_days=5)

    assert result["recommendedSupplierCode"] == "BP-V-002"
    assert "LEAD_TIME_EXCEEDS_REQUIRED_WINDOW" in result["rejectedSuppliers"][0]["reasonCodes"]


def test_no_alternative_returns_explanation_and_requires_human_review():
    result = recommend([candidate(active=False)])

    assert result["status"] == "NO_ALTERNATIVE"
    assert result["recommendedSupplierCode"] is None
    assert result["requiresHumanApproval"] is True
    assert result["reasonCodes"] == ["NO_ELIGIBLE_ALTERNATIVE", "HUMAN_REVIEW_REQUIRED"]


def test_response_obeys_ai_contract_fields():
    result = recommend([candidate()])

    assert result["scenario"] == "SUPPLIER_BLOCKED"
    assert result["correlationId"] == "CORR-177876-001"
    assert result["requiresHumanApproval"] is True
    assert result["reasonCodes"]
    assert result["expiresAt"] == "2026-12-02T19:00:00Z"
    assert result["dataUsed"]["materialCode"] == "GPU001"


def test_agent_does_not_mutate_input_candidates():
    suppliers = [candidate()]
    original = deepcopy(suppliers)

    recommend(suppliers)

    assert suppliers == original


def test_invalid_request_is_rejected():
    with pytest.raises(AgentInputError):
        recommend([candidate()], required_quantity=0)


def test_invalid_moq_or_mpq_is_not_eligible():
    result = recommend([candidate(moq=0)])

    assert result["status"] == "NO_ALTERNATIVE"
    assert "MOQ_INVALID_OR_MISSING" in result["rejectedSuppliers"][0]["reasonCodes"]


def test_supplier_capacity_explicitly_unavailable_is_rejected():
    result = recommend([candidate(available=False)])

    assert result["status"] == "NO_ALTERNATIVE"
    assert "SUPPLIER_CAPACITY_UNAVAILABLE" in result["rejectedSuppliers"][0]["reasonCodes"]


def test_unknown_capacity_is_reported_but_not_assumed():
    supplier = candidate()
    supplier.pop("available")

    result = recommend([supplier])

    assert result["status"] == "RECOMMENDED"
    assert "CAPACITY_NOT_REPORTED" in result["alternatives"][0]["reasonCodes"]
    assert result["alternatives"][0]["available"] is None
