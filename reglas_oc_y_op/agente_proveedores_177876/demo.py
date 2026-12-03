"""Demostración local con datos explícitamente simulados.

Ejecutar desde la raíz del repositorio:
    python -m reglas_oc_y_op.agente_proveedores_177876.demo
"""

import json

from .agente import recommend_supplier


SUPPLIERS = [
    {
        "supplier_code": "BP-V-001",
        "card_code": "BP-V-001",
        "mapping_confirmed": True,
        "mapping_source": "SIMULATED_DEMO_FIXTURE",
        "material_code": "GPU001",
        "bp_type": "V",
        "active": True,
        "blocked_scopes": ["PURCHASES"],
        "homologated": True,
        "lead_time_days": 2,
        "moq": 10,
        "order_multiple": 5,
        "preferred": True,
        "unit_price": 2450.00,
        "performance_score": 95.0,
        "available": True,
    },
    {
        "supplier_code": "BP-V-002",
        "card_code": "BP-V-002",
        "mapping_confirmed": True,
        "mapping_source": "SIMULATED_DEMO_FIXTURE",
        "material_code": "GPU001",
        "bp_type": "V",
        "active": True,
        "blocked_scopes": [],
        "homologated": True,
        "lead_time_days": 3,
        "moq": 10,
        "order_multiple": 5,
        "preferred": False,
        "unit_price": 2500.00,
        "performance_score": 93.0,
        "available": True,
    },
    {
        "supplier_code": "BP-V-003",
        "card_code": "BP-V-003",
        "mapping_confirmed": True,
        "mapping_source": "SIMULATED_DEMO_FIXTURE",
        "material_code": "GPU001",
        "bp_type": "V",
        "active": True,
        "blocked_scopes": [],
        "homologated": True,
        "lead_time_days": 4,
        "moq": 10,
        "order_multiple": 10,
        "preferred": True,
        "unit_price": 2300.00,
        "performance_score": 90.0,
        "available": None,
    },
]


if __name__ == "__main__":
    result = recommend_supplier(
        material_code="GPU001",
        required_quantity=13,
        suppliers=SUPPLIERS,
        required_by_days=5,
        correlation_id="DEMO-177876-GPU001",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
