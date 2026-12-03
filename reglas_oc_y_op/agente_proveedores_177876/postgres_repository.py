"""Acceso de solo lectura a las reglas de proveedores del agente 177876.

Los estados de Business Partners se proyectan desde el catálogo didáctico
simulado. Esta capa no crea ni modifica proveedores, homologaciones u OC.
"""

import importlib.util
import os
from datetime import date
from pathlib import Path
from typing import Any

import psycopg2


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_BP_CATALOG = (
    ROOT_DIR
    / "Business-Partners"
    / "CristianGodinez_BP_events.json"
)


def connect_from_env():
    """Conecta a la base aislada del agente usando variables de entorno."""
    password = os.getenv("PG_AGENT_PASSWORD")
    if not password:
        raise RuntimeError(
            "Define PG_AGENT_PASSWORD en el entorno antes de conectar."
        )

    return psycopg2.connect(
        host=os.getenv("PG_AGENT_HOST", "127.0.0.1"),
        port=int(os.getenv("PG_AGENT_PORT", "55432")),
        dbname=os.getenv("PG_AGENT_DB", "erp_agent_177876"),
        user=os.getenv("PG_AGENT_USER", "erp_agent"),
        password=password,
        connect_timeout=5,
    )


def load_simulated_bp_states(
    catalog_path: str | Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Proyecta los estados finales del catálogo BP, identificado como simulado."""
    source = Path(catalog_path) if catalog_path else DEFAULT_BP_CATALOG

    if not source.is_file():
        raise FileNotFoundError(f"No se encontró el catálogo BP: {source}")

    validator_path = (
        ROOT_DIR
        / "Business-Partners"
        / "CristianGodinez"
        / "business_partner_events_cristian.py"
    )

    spec = importlib.util.spec_from_file_location(
        "bp_event_validator_177876",
        validator_path,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("No se pudo cargar el validador de eventos BP.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    catalog = module.load_catalog(source)
    if catalog.get("simulated_data") is not True:
        raise ValueError("El catálogo BP no está identificado como simulado.")

    projection = module.project_events(catalog)
    return projection["partners"]


def _homologation_is_current(
    row: dict[str, Any],
    as_of_date: date,
) -> bool | None:
    """Devuelve True, False o None si no existe evidencia de homologación."""
    status = row["homologation_status"]

    if status is None:
        return None

    if status != "APPROVED":
        return False

    valid_from = row["valid_from"]
    valid_until = row["valid_until"]

    return (
        valid_from is not None
        and valid_from <= as_of_date
        and (valid_until is None or valid_until >= as_of_date)
    )


def load_supplier_candidates(
    connection,
    material_code: str,
    partner_states: dict[str, dict[str, Any]],
    *,
    as_of_date: date | None = None,
) -> list[dict[str, Any]]:
    """Lee reglas de suministro y las combina con el mapeo y estado del BP.

    Se utiliza LEFT JOIN para no ocultar reglas cuyo proveedor todavía no
    tiene un CardCode vinculado. Esos registros deberán ser rechazados por
    el agente al faltar el mapeo o el estado verificable del socio.
    """
    if not isinstance(material_code, str) or not material_code.strip():
        raise ValueError("material_code debe ser texto no vacío.")

    if not isinstance(partner_states, dict):
        raise TypeError("partner_states debe ser un diccionario de estados BP.")

    effective_date = as_of_date or date.today()

    query = """
        SELECT
            m.code AS material_code,
            sr.supplier_code,
            sr.preferred,
            sr.lead_time_days,
            sr.moq,
            sr.order_multiple,
            bp_map.card_code,
            bp_map.mapping_source,
            h.status AS homologation_status,
            h.valid_from,
            h.valid_until,
            h.evidence_ref AS homologation_evidence_ref
        FROM supplier_rules AS sr
        JOIN materials AS m
            ON m.id = sr.material_id
        LEFT JOIN supplier_business_partner_map AS bp_map
            ON bp_map.supplier_code = sr.supplier_code
        LEFT JOIN supplier_homologations AS h
            ON h.card_code = bp_map.card_code
        WHERE m.code = %s
        ORDER BY sr.supplier_code;
    """

    with connection.cursor() as cursor:
        cursor.execute(query, (material_code,))
        columns = [item[0] for item in cursor.description]
        rows = [
            dict(zip(columns, values))
            for values in cursor.fetchall()
        ]

    candidates = []

    for row in rows:
        card_code = row["card_code"]
        mapping_source = row["mapping_source"]

        mapping_confirmed = (
            isinstance(card_code, str)
            and bool(card_code.strip())
            and isinstance(mapping_source, str)
            and bool(mapping_source.strip())
        )

        partner = (
            partner_states.get(card_code)
            if mapping_confirmed
            else None
        )

        candidates.append({
            "supplier_code": row["supplier_code"],
            "card_code": card_code if mapping_confirmed else None,
            "mapping_confirmed": mapping_confirmed,
            "mapping_source": mapping_source if mapping_confirmed else None,
            "material_code": row["material_code"],
            "bp_type": partner.get("bp_type") if partner else None,
            "active": partner.get("active") if partner else None,
            "blocked_scopes": partner.get("blocked") if partner else None,
            "homologated": _homologation_is_current(
                row,
                effective_date,
            ),
            "homologation_status": row["homologation_status"],
            "homologation_evidence_ref": row["homologation_evidence_ref"],
            "lead_time_days": row["lead_time_days"],
            "moq": row["moq"],
            "order_multiple": row["order_multiple"],
            "preferred": row["preferred"],
            # Estos atributos no existen en supplier_rules.
            # No se inventan ni se infieren.
            "unit_price": None,
            "performance_score": None,
            "available": None,
        })

    return candidates
