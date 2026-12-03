import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from agente import decidir, planear  # noqa: E402

def etapa(secuencia=1, **cambios):
    base = {"secuencia": secuencia, "nombre": "E", "material": "M", "inventario": 100,
            "procesadas": 100, "retrabajadas": 0, "desechadas": 0}
    return {**base, **cambios}

def test_sin_desecho_no_pide_extra():
    assert planear([etapa()], 30) == {1: 30}

def test_planea_hacia_atras():
    etapas = [etapa(1, desechadas=10), etapa(2, desechadas=20)]
    assert planear(etapas, 36) == {2: 45, 1: 50}

def test_alertas_y_escalamiento():
    r = decidir([etapa(desechadas=10, retrabajadas=20, inventario=5)], 9)
    texto = " ".join(r[0]["decisiones"])
    assert all(p in texto for p in ("ALERTA", "RECOMENDACIÓN", "ESCALAR"))

def test_aprobada():
    assert decidir([etapa()], 10)[0]["decisiones"][0].startswith("APROBADA")

def test_datos_invalidos():
    with pytest.raises(ValueError):
        planear([etapa(desechadas=100)], 10)
