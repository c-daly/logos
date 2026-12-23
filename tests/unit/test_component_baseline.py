"""Regression checks for the component reference's independent scoring controls."""

import json
from typing import Any

from tests.e2e.run_component_baseline import (
    CORPUS,
    entity_observation,
    topological_control,
)


def test_frozen_topological_controls() -> None:
    corpus = json.loads(CORPUS.read_text())
    for case in corpus["planning"]:
        assert topological_control(case) in case["expected_paths"]


def test_optional_entity_change_details_are_preserved() -> None:
    diff: dict[str, Any] = {
        "operation": "delete",
        "before": {"location": "bin"},
        "after": None,
        "changed_properties": None,
    }
    assert entity_observation(diff, {})["changed_properties"] is None
    diff["changed_properties"] = []
    assert entity_observation(diff, {})["changed_properties"] == []
