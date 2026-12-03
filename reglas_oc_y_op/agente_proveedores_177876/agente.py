"""Agente basado en conocimiento para recomendar proveedores alternativos.

El agente combina:
- Reglas duras de elegibilidad (RN-OC-02 y reglas de Business Partners).
- Reglas de lote de compra (RN-OC-01: MOQ y múltiplo MPQ).
- Selección por utilidad lexicográfica: Lead Time, precio, desempeño y preferencia.

No crea ni modifica órdenes de compra, proveedores ni inventarios. Devuelve una
recomendación explicable para aprobación humana, conforme al contrato de IA ERP.

Entrada normalizada por candidato:
    supplier_code, card_code, mapping_confirmed, mapping_source,
    material_code, bp_type, active, blocked_scopes, homologated,
    lead_time_days, moq, order_multiple.

Campos opcionales:
    unit_price, performance_score (0..100), available.

La capa de integración debe unir supplier_rules.supplier_code con el CardCode
del Business Partner y proporcionar el estado de homologación desde una fuente
vigente y autorizada. Si falta ese dato, el agente no recomienda al proveedor.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable
from uuid import uuid4


class AgentInputError(ValueError):
    """La solicitud del agente contiene datos obligatorios inválidos."""


class SupplierAlternativeAgent:
    """Evalúa proveedores elegibles y devuelve alternativas ordenadas."""

    SCENARIO = "SUPPLIER_BLOCKED"

    def recommend(
        self,
        material_code: str,
        required_quantity: int,
        suppliers: Iterable[dict[str, Any]],
        *,
        required_by_days: int | None = None,
        correlation_id: str | None = None,
        now: datetime | None = None,
        ttl_minutes: int = 60,
    ) -> dict[str, Any]:
        """Genera una recomendación sin modificar los datos de entrada.

        Orden de selección:
        1. Menor Lead Time (días).
        2. Menor precio unitario, cuando está disponible.
        3. Mayor desempeño, cuando está disponible.
        4. Proveedor preferente como desempate.
        5. Código de proveedor para garantizar un resultado determinista.

        Si se proporciona required_by_days, se descartan candidatos cuyo Lead
        Time exceda la ventana disponible.
        """
        self._require_text(material_code, "material_code")
        self._require_positive_int(required_quantity, "required_quantity")
        if required_by_days is not None:
            self._require_nonnegative_int(required_by_days, "required_by_days")
        self._require_positive_int(ttl_minutes, "ttl_minutes")

        candidate_list = list(suppliers)
        for candidate in candidate_list:
            if not isinstance(candidate, dict):
                raise AgentInputError("Cada proveedor debe ser un objeto/dict")

        evaluated: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []

        for candidate in candidate_list:
            codes = self._eligibility_reasons(
                candidate,
                material_code=material_code,
                required_by_days=required_by_days,
            )
            supplier_code = candidate.get("supplier_code")
            if codes:
                rejected.append(
                    {
                        "supplierCode": supplier_code,
                        "reasonCodes": codes,
                    }
                )
                continue

            lead_time = candidate["lead_time_days"]
            moq = candidate["moq"]
            multiple = candidate["order_multiple"]
            suggested_quantity = self.calculate_order_quantity(
                required_quantity, moq, multiple
            )
            info_codes = [
                "SUPPLIER_MAPPING_CONFIRMED",
                "ACTIVE_SUPPLIER",
                "PURCHASES_NOT_BLOCKED",
                "HOMOLOGATION_CONFIRMED",
                "MATERIAL_RULE_MATCH",
                "MOQ_MPQ_APPLIED",
            ]
            if required_by_days is not None:
                info_codes.append("LEAD_TIME_WITHIN_REQUIRED_WINDOW")
            if candidate.get("available") is None:
                info_codes.append("CAPACITY_NOT_REPORTED")
            else:
                info_codes.append("CAPACITY_CONFIRMED")

            evaluated.append(
                {
                    "supplierCode": supplier_code,
                    "cardCode": candidate["card_code"],
                    "mappingSource": candidate["mapping_source"],
                    "materialCode": material_code,
                    "leadTimeDays": lead_time,
                    "unitPrice": self._optional_price(candidate.get("unit_price")),
                    "performanceScore": self._optional_performance(
                        candidate.get("performance_score")
                    ),
                    "preferred": bool(candidate.get("preferred", False)),
                    "available": candidate.get("available"),
                    "suggestedQuantity": suggested_quantity,
                    "reasonCodes": info_codes,
                }
            )

        evaluated.sort(key=self._ranking_key)
        for rank, alternative in enumerate(evaluated, start=1):
            alternative["rank"] = rank

        current_time = now or datetime.now(timezone.utc)
        if current_time.tzinfo is None or current_time.utcoffset() is None:
            raise AgentInputError("now debe incluir zona horaria")
        expires_at = current_time.astimezone(timezone.utc) + timedelta(
            minutes=ttl_minutes
        )

        selected = evaluated[0] if evaluated else None
        if selected:
            status = "RECOMMENDED"
            reason_codes = [
                "ALTERNATIVE_SUPPLIER_SELECTED",
                "RANKED_BY_LEAD_TIME_PRICE_PERFORMANCE",
                "HUMAN_APPROVAL_REQUIRED",
            ]
        else:
            status = "NO_ALTERNATIVE"
            reason_codes = ["NO_ELIGIBLE_ALTERNATIVE", "HUMAN_REVIEW_REQUIRED"]

        return {
            "recommendationId": str(uuid4()),
            "scenario": self.SCENARIO,
            "correlationId": correlation_id or str(uuid4()),
            "materialCode": material_code,
            "requiredQuantity": required_quantity,
            "requiredByDays": required_by_days,
            "status": status,
            "recommendedSupplierCode": (
                selected["supplierCode"] if selected else None
            ),
            "suggestedPurchaseQuantity": (
                selected["suggestedQuantity"] if selected else None
            ),
            "reasonCodes": reason_codes,
            "alternatives": evaluated,
            "rejectedSuppliers": rejected,
            "dataUsed": {
                "materialCode": material_code,
                "requiredQuantity": required_quantity,
                "requiredByDays": required_by_days,
                "supplierCodesEvaluated": [
                    item.get("supplier_code") for item in candidate_list
                ],
                "rankingFields": [
                    "lead_time_days",
                    "unit_price",
                    "performance_score",
                    "preferred",
                ],
            },
            "requiresHumanApproval": True,
            "expiresAt": expires_at.isoformat().replace("+00:00", "Z"),
        }

    @staticmethod
    def calculate_order_quantity(
        required_quantity: int, moq: int, order_multiple: int
    ) -> int:
        """Aplica RN-OC-01: MOQ y redondeo al múltiplo MPQ."""
        SupplierAlternativeAgent._require_positive_int(
            required_quantity, "required_quantity"
        )
        SupplierAlternativeAgent._require_positive_int(moq, "moq")
        SupplierAlternativeAgent._require_positive_int(
            order_multiple, "order_multiple"
        )
        base_quantity = max(required_quantity, moq)
        return math.ceil(base_quantity / order_multiple) * order_multiple

    @classmethod
    def _eligibility_reasons(
        cls,
        candidate: dict[str, Any],
        *,
        material_code: str,
        required_by_days: int | None,
    ) -> list[str]:
        reasons: list[str] = []
        supplier_code = candidate.get("supplier_code")
        card_code = candidate.get("card_code")

        if not isinstance(supplier_code, str) or not supplier_code.strip():
            reasons.append("SUPPLIER_CODE_MISSING")
        if not isinstance(card_code, str) or not card_code.strip():
            reasons.append("BUSINESS_PARTNER_CARDCODE_MISSING")

        mapping_source = candidate.get("mapping_source")
        if (
            candidate.get("mapping_confirmed") is not True
            or not isinstance(mapping_source, str)
            or not mapping_source.strip()
        ):
            reasons.append("SUPPLIER_MAPPING_NOT_CONFIRMED")

        if candidate.get("material_code") != material_code:
            reasons.append("MATERIAL_NOT_COVERED")

        partner_type = candidate.get("bp_type")
        if partner_type is None:
            reasons.append("BUSINESS_PARTNER_TYPE_UNKNOWN")
        elif partner_type != "V":
            reasons.append("BUSINESS_PARTNER_IS_NOT_VENDOR")

        if candidate.get("active") is not True:
            reasons.append(
                "SUPPLIER_INACTIVE"
                if candidate.get("active") is False
                else "SUPPLIER_ACTIVE_STATUS_UNKNOWN"
            )

        blocked_scopes = candidate.get("blocked_scopes")
        if not isinstance(blocked_scopes, (list, tuple, set)):
            reasons.append("PURCHASE_BLOCK_STATUS_UNKNOWN")
        elif "PURCHASES" in blocked_scopes or "ALL" in blocked_scopes:
            reasons.append("SUPPLIER_BLOCKED_FOR_PURCHASES")

        if candidate.get("homologated") is not True:
            reasons.append(
                "HOMOLOGATION_NOT_CONFIRMED"
                if candidate.get("homologated") is None
                else "SUPPLIER_NOT_HOMOLOGATED"
            )

        if candidate.get("available") is False:
            reasons.append("SUPPLIER_CAPACITY_UNAVAILABLE")
        elif candidate.get("available") not in (None, True):
            reasons.append("SUPPLIER_CAPACITY_STATUS_INVALID")

        lead_time = candidate.get("lead_time_days")
        if not cls._is_nonnegative_int(lead_time):
            reasons.append("LEAD_TIME_INVALID_OR_MISSING")
        elif required_by_days is not None and lead_time > required_by_days:
            reasons.append("LEAD_TIME_EXCEEDS_REQUIRED_WINDOW")

        moq = candidate.get("moq")
        if not cls._is_positive_int(moq):
            reasons.append("MOQ_INVALID_OR_MISSING")

        multiple = candidate.get("order_multiple")
        if not cls._is_positive_int(multiple):
            reasons.append("MPQ_INVALID_OR_MISSING")

        price = candidate.get("unit_price")
        if price is not None and not cls._is_nonnegative_number(price):
            reasons.append("UNIT_PRICE_INVALID")

        performance = candidate.get("performance_score")
        if performance is not None and (
            not cls._is_nonnegative_number(performance) or performance > 100
        ):
            reasons.append("PERFORMANCE_SCORE_INVALID")

        preferred = candidate.get("preferred", False)
        if type(preferred) is not bool:
            reasons.append("PREFERRED_FLAG_INVALID")

        return reasons

    @staticmethod
    def _ranking_key(candidate: dict[str, Any]) -> tuple[Any, ...]:
        price = candidate["unitPrice"]
        performance = candidate["performanceScore"]
        return (
            candidate["leadTimeDays"],
            price is None,
            price if price is not None else math.inf,
            performance is None,
            -(performance if performance is not None else -1),
            not candidate["preferred"],
            candidate["supplierCode"],
        )

    @staticmethod
    def _optional_price(value: Any) -> float | None:
        return float(value) if value is not None else None

    @staticmethod
    def _optional_performance(value: Any) -> float | None:
        return float(value) if value is not None else None

    @staticmethod
    def _is_nonnegative_int(value: Any) -> bool:
        return type(value) is int and value >= 0

    @staticmethod
    def _is_positive_int(value: Any) -> bool:
        return type(value) is int and value > 0

    @staticmethod
    def _is_nonnegative_number(value: Any) -> bool:
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
            and value >= 0
        )

    @staticmethod
    def _require_text(value: Any, field: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise AgentInputError(f"{field} debe ser texto no vacío")

    @staticmethod
    def _require_positive_int(value: Any, field: str) -> None:
        if type(value) is not int or value <= 0:
            raise AgentInputError(f"{field} debe ser un entero mayor que cero")

    @staticmethod
    def _require_nonnegative_int(value: Any, field: str) -> None:
        if type(value) is not int or value < 0:
            raise AgentInputError(f"{field} debe ser un entero no negativo")


def recommend_supplier(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Interfaz funcional rápida para ejecutar el agente."""
    return SupplierAlternativeAgent().recommend(*args, **kwargs)
