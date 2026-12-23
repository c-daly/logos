"""Regression checks for the component reference's independent scoring controls."""

import json
import subprocess
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

from logos_observability.cognition import BaselineRun
from tests.e2e import run_component_baseline as harness
from tests.e2e.functional_baseline import sha256
from tests.e2e.run_component_baseline import (
    CORPUS,
    ComponentRun,
    checkout_snapshot,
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


def temporary_checkout(tmp_path: Path) -> Path:
    repo = tmp_path / "sophia"
    source = repo / "src" / "sophia"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text("# synthetic component checkout\n")
    for args in (
        ["git", "init", "-q"],
        ["git", "add", "src"],
        [
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Initial source",
        ],
    ):
        subprocess.run(args, cwd=repo, check=True, capture_output=True)
    return repo


@pytest.mark.parametrize("failure", ["state_import", "state_start", "root_import"])
def test_component_setup_failure_preserves_completed_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    repo = temporary_checkout(tmp_path)
    corpus = json.loads(CORPUS.read_text())
    # The regression concerns finalization and independent controls, not
    # planner correctness. Supply one known, completed planning result.
    corpus["planning"] = corpus["planning"][:1]
    corpus_path = tmp_path / "corpus.json"
    corpus_path.write_text(json.dumps(corpus))
    expected_steps = corpus["planning"][0]["expected_paths"][0]
    package = ModuleType("sophia")
    package.__file__ = str(repo / "src" / "sophia" / "__init__.py")
    graph = SimpleNamespace(KnowledgeGraph=Mock(), Node=Mock(), Edge=Mock())
    planner = SimpleNamespace(
        Planner=Mock(
            return_value=SimpleNamespace(
                plan=lambda _: [
                    {"id": action, "type": "action"} for action in expected_steps
                ]
            )
        )
    )
    real_import = harness.importlib.import_module
    real_version = harness.version

    def import_module(name: str, package_name: str | None = None) -> Any:
        if name == "sophia":
            if failure == "root_import":
                raise ImportError("injected package failure")
            return package
        if name == "sophia.knowledge_graph":
            return graph
        if name == "sophia.planner":
            return planner
        if name == "sophia.cwm_a":
            if failure == "state_import":
                raise ImportError("injected state import failure")
            return SimpleNamespace(
                CWMAStateService=Mock(
                    side_effect=RuntimeError("injected state start failure")
                )
            )
        return real_import(name, package_name)

    output = tmp_path / "run"
    monkeypatch.setattr(harness.importlib, "import_module", import_module)
    if failure == "state_import":

        def version(name: str) -> str:
            if name == "networkx":
                raise PackageNotFoundError(name)
            return real_version(name)

        monkeypatch.setattr(harness, "version", version)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_component_baseline",
            "--sophia-dir",
            str(repo),
            "--corpus",
            str(corpus_path),
            "--output",
            str(output),
        ],
    )
    with pytest.raises(SystemExit) as error:
        harness.main()
    assert error.value.code == 1
    baseline = BaselineRun.model_validate_json((output / "baseline.json").read_text())
    manifest = json.loads((output / "manifest.json").read_text())
    assert baseline.manifest.model_dump(mode="json") == manifest
    assert manifest["settings"]["run_status"] == "incomplete"
    if failure == "state_import":
        assert manifest["settings"]["packages"]["networkx"] is None
    assert len(baseline.cases) == 2 * (1 + len(corpus["state"]))
    actual_planning, control_planning = baseline.cases[:2]
    assert actual_planning.outcome == (
        "unmeasured" if failure == "root_import" else "passed"
    )
    assert control_planning.outcome == "passed"
    for case in baseline.cases[2:]:
        if case.intervention == "actual":
            assert case.outcome == "unmeasured"
            assert case.reason is not None and "injected" in case.reason
            assert case.measurements == ()
        else:
            assert case.outcome == "passed"
    for artifact in baseline.manifest.artifacts:
        assert sha256(output / artifact.path) == artifact.sha256


def test_component_manifest_identifies_dirty_checkouts(tmp_path: Path) -> None:
    repo = temporary_checkout(tmp_path)
    clean = checkout_snapshot(repo)
    assert clean["dirty"] is False
    assert clean["status"] == []
    source = repo / "src" / "sophia"
    (source / "__init__.py").write_text("# edited initializer\n")
    (source / "untracked.py").write_text("# untracked source\n")
    run = ComponentRun(tmp_path / "run", CORPUS, repo)
    subprocess.run(
        ["git", "add", "src/sophia/untracked.py"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    run.finish("complete")
    baseline = BaselineRun.model_validate_json((run.root / "baseline.json").read_text())
    checkouts = baseline.manifest.settings["source_checkouts"]
    assert isinstance(checkouts, dict)
    assert checkouts["sophia"] == {
        "initial": {
            "revision": clean["revision"],
            "dirty": True,
            "status": [" M src/sophia/__init__.py", "?? src/sophia/untracked.py"],
        },
        "final": {
            "revision": clean["revision"],
            "dirty": True,
            "status": [" M src/sophia/__init__.py", "A  src/sophia/untracked.py"],
        },
    }
    assert baseline.manifest.revisions["sophia"] == clean["revision"]
    assert "logos" in checkouts
