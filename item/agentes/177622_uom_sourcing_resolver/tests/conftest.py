import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from uom_sourcing.repository import JsonRepository  # noqa: E402

SEED = BASE / "data" / "seed.json"


@pytest.fixture
def raw():
    return JsonRepository(SEED).raw()


@pytest.fixture
def dataset():
    return JsonRepository(SEED).load()
