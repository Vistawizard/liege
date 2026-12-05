from pathlib import Path

import pytest

from liege.bench.scenario import load_scenario

SCENARIO_DIR = Path(__file__).parent.parent / "scenarios"


@pytest.fixture
def scenario():
    return lambda name: load_scenario(SCENARIO_DIR / f"{name}.yaml")
