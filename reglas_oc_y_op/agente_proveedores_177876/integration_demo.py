"""Prueba positiva PostgreSQL -> Business Partners -> agente.

Todos los datos SQL de esta prueba son ficticios.
Se ejecutan dentro de una transacción que siempre termina en ROLLBACK.
No crea órdenes de compra ni modifica el catálogo BP.
"""

import json
from datetime import date, timedelta

from .agente import recommend_supplier
from .postgres_repository import (
    connect_from_env,
    load_simulated_bp_states,
    load_supplier_candidates,
)


FIXTURE_SOURCE = "TEST_FIXTURE:integration_demo.py"

FIXTURES = [
    {
        "supplier_code": "SUP-177876-BLK",
        "card_code": "BP-V-TEST-BLK",
        "lead_time": 1,
        "moq": 10,
        "multiple": 5,
        "preferred": True,
        "homologation_status": "APPROVED",
        "validity": "CURRENT",
        "blocked": ["PURCHASES"],
    },
    {
        "supplier_code": "SUP-177876-001",
        "card_code": "BP-V-001",
        "lead_time": 4,
        "moq": 10,
        "multiple": 5,
        "preferred": False,
        "homologation_status": "APPROVED",
        "validity": "CURRENT",
        "blocked": [],
    },
    {
        "supplier_code": "SUP-177876-002",
        "card_code": "BP-V-TEST-002",
        "lead_time": 3,
        "moq": 12,
        "multiple": 4,
        "preferred": False,
        "homologation_status": "APPROVED",
        "validity": "CURRENT",
        "blocked": [],
    },
    {
        "supplier_code": "SUP-177876-SUS",
        "card_code": "BP-V-TEST-SUS",
        "lead_time": 2,
        "moq": 10,
        "multiple": 5,
        "preferred": True,
        "homologation_status": "SUSPENDED",
        "validity": "CURRENT",
        "blocked": [],
    },
    {
        "supplier_code": "SUP-177876-EXP",
        "card_code": "BP-V-TEST-EXP",
        "lead_time": 1,
        "moq": 10,
        "multiple": 5,
        "preferred": True,
        "homologation_status": "APPROVED",
        "validity": "EXPIRED",
        "blocked": [],
    },
]


def synthetic_partner(card_code, blocked=None):
    """Estado BP ficticio, usado exclusivamente en esta prueba."""
    return {
        "card_code": card_code,
        "bp_type": "V",
        "active": True,
        "blocked": list(blocked or []),
    }


def seed_fixture(cursor, material_id):
    today = date.today()

    for item in FIXTURES:
        cursor.execute(
            """
            INSERT INTO supplier_rules
                (material_id, supplier_code, preferred,
                 lead_time_days, moq, order_multiple)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                material_id,
                item["supplier_code"],
                item["preferred"],
                item["lead_time"],
                item["moq"],
                item["multiple"],
            ),
        )

        cursor.execute(
            """
            INSERT INTO supplier_business_partner_map
                (supplier_code, card_code, mapping_source)
            VALUES (%s, %s, %s)
            """,
            (
                item["supplier_code"],
                item["card_code"],
                FIXTURE_SOURCE,
            ),
        )

        if item["validity"] == "EXPIRED":
            valid_from = today - timedelta(days=30)
            valid_until = today - timedelta(days=1)
        else:
            valid_from = today - timedelta(days=7)
            valid_until = today + timedelta(days=30)

        cursor.execute(
            """
            INSERT INTO supplier_homologations
                (card_code, status, valid_from, valid_until, evidence_ref)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                item["card_code"],
                item["homologation_status"],
                valid_from,
                valid_until,
                FIXTURE_SOURCE,
            ),
        )


def main():
    # Estados reales del catálogo didáctico, sin modificarlo.
    partners = load_simulated_bp_states()
    catalog_partner_count = len(partners)

    # Estados adicionales completamente sintéticos para probar bloqueos,
    # homologaciones y el ranking de varias alternativas.
    for item in FIXTURES:
        if item["card_code"] != "BP-V-001":
            partners[item["card_code"]] = synthetic_partner(
                item["card_code"],
                item["blocked"],
            )

    connection = connect_from_env()
    test_supplier_codes = [item["supplier_code"] for item in FIXTURES]
    test_card_codes = [item["card_code"] for item in FIXTURES]

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM materials WHERE code = %s",
                ("GPU001",),
            )
            material = cursor.fetchone()

            if material is None:
                raise RuntimeError("No existe el material GPU001.")

            # Evita sobrescribir datos que no pertenezcan a esta prueba.
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM supplier_rules
                WHERE supplier_code = ANY(%s)
                """,
                (test_supplier_codes,),
            )
            if cursor.fetchone()[0]:
                raise RuntimeError(
                    "Ya existen códigos de prueba. No se modificó ningún dato."
                )

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM supplier_business_partner_map
                WHERE supplier_code = ANY(%s)
                   OR card_code = ANY(%s)
                """,
                (test_supplier_codes, test_card_codes),
            )
            if cursor.fetchone()[0]:
                raise RuntimeError(
                    "Ya existen mapeos de prueba. No se modificó ningún dato."
                )

            seed_fixture(cursor, material[0])

        candidates = load_supplier_candidates(
            connection,
            "GPU001",
            partners,
        )

        recommendation = recommend_supplier(
            material_code="GPU001",
            required_quantity=13,
            suppliers=candidates,
            required_by_days=5,
            correlation_id="PG-177876-GPU001-POSITIVE",
        )

        rejected = {
            item["supplierCode"]: item["reasonCodes"]
            for item in recommendation["rejectedSuppliers"]
        }

        assert recommendation["status"] == "RECOMMENDED"
        assert recommendation["recommendedSupplierCode"] == "SUP-177876-002"

        assert [
            item["supplierCode"]
            for item in recommendation["alternatives"]
        ] == [
            "SUP-177876-002",
            "SUP-177876-001",
        ]

        assert recommendation["suggestedPurchaseQuantity"] == 16

        assert "SUPPLIER_BLOCKED_FOR_PURCHASES" in rejected[
            "SUP-177876-BLK"
        ]
        assert "SUPPLIER_NOT_HOMOLOGATED" in rejected[
            "SUP-177876-SUS"
        ]
        assert "SUPPLIER_NOT_HOMOLOGATED" in rejected[
            "SUP-177876-EXP"
        ]

        result = {
            "source": "POSTGRESQL + BP_CATALOG_AND_TEST_FIXTURES",
            "material": "GPU001",
            "catalog_partners_loaded": catalog_partner_count,
            "synthetic_partner_states": len(FIXTURES) - 1,
            "postgres_candidates": len(candidates),
            "status": recommendation["status"],
            "recommended_supplier": recommendation[
                "recommendedSupplierCode"
            ],
            "suggested_purchase_quantity": recommendation[
                "suggestedPurchaseQuantity"
            ],
            "eligible_ranking": [
                {
                    "supplier": item["supplierCode"],
                    "card_code": item["cardCode"],
                    "lead_time_days": item["leadTimeDays"],
                    "quantity": item["suggestedQuantity"],
                }
                for item in recommendation["alternatives"]
            ],
            "rejected_suppliers": rejected,
            "requires_human_approval": recommendation[
                "requiresHumanApproval"
            ],
            "fixture_source": FIXTURE_SOURCE,
        }

        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("\nPOSITIVE INTEGRATION TEST: OK")

    finally:
        # Revierte todas las inserciones aunque la prueba falle.
        connection.rollback()
        connection.close()

    # Comprueba desde otra conexión que los registros de prueba no quedaron.
    verify = connect_from_env()
    try:
        with verify.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM supplier_rules
                WHERE supplier_code = ANY(%s)
                """,
                (test_supplier_codes,),
            )
            remaining_rules = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM supplier_business_partner_map
                WHERE supplier_code = ANY(%s)
                """,
                (test_supplier_codes,),
            )
            remaining_mappings = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM supplier_homologations
                WHERE card_code = ANY(%s)
                """,
                (test_card_codes,),
            )
            remaining_homologations = cursor.fetchone()[0]

        assert remaining_rules == 0
        assert remaining_mappings == 0
        assert remaining_homologations == 0

        print(
            "\nROLLBACK VERIFIED: OK"
            f"\nReglas restantes: {remaining_rules}"
            f"\nMapeos restantes: {remaining_mappings}"
            f"\nHomologaciones restantes: {remaining_homologations}"
        )
    finally:
        verify.close()


if __name__ == "__main__":
    main()
