import sys
from pathlib import Path

import pytest

CARPETA_AGENTE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CARPETA_AGENTE))

import calculo  # noqa: E402


@pytest.fixture
def escenario():
    return calculo.cargar_escenario(CARPETA_AGENTE / "datos" / "escenario_rutas.json")


@pytest.fixture
def parametros(escenario):
    return dict(escenario["parametros"])
