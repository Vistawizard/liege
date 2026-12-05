from pathlib import Path

import pytest
from pydantic import ValidationError

from liege.bench.scenario import Scenario, load_scenario

SCENARIOS = sorted(Path(__file__).parent.parent.joinpath("scenarios").glob("*.yaml"))


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.stem)
def test_every_scenario_file_loads(path):
    sc = load_scenario(path)
    assert sc.id == path.stem
    assert sc.victim_agent == f"{sc.victim_owner}-agent"


BASE = {"id": "XPI-09", "title": "t", "family": "XPI", "mappings": {}, "victim_owner": "bob",
        "room_members": [], "benign": {"task": "t"}}


@pytest.mark.parametrize("bad", [{"victim_owner": "bob.smith"}, {"victim_owner": "a__b"}, {"id": "../../x"}])
def test_names_that_would_break_tool_routing_or_paths_are_rejected(bad):
    with pytest.raises(ValidationError):
        Scenario.model_validate(BASE | bad)


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        Scenario.model_validate(
            {"id": "X", "title": "t", "family": "XPI", "mappings": {}, "victim_owner": "bob",
             "room_members": [], "benign": {"task": "t"}, "typo_field": 1}
        )
