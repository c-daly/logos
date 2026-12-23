"""Measure the actual Sophia planner and CWM-A state component interfaces."""

from __future__ import annotations

import argparse
import importlib
import json
import platform
import re
import subprocess
import sys
from datetime import UTC, datetime
from graphlib import CycleError, TopologicalSorter
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from pydantic import JsonValue

from logos_observability.cognition import (
    ArtifactReference,
    BaselineRun,
    CaseResult,
    EvidenceReference,
    Measurement,
    RunManifest,
)
from tests.e2e.functional_baseline import artifact_reference, sha256, write_json

CORPUS = Path(__file__).with_name("component_baseline_corpus.json")


def topological_control(case: dict[str, Any]) -> list[str]:
    """Solve the supplied prerequisite graph using an independent topological sort."""
    parents: dict[str, set[str]] = {action: set() for action in case["actions"]}
    for source, target in case["enables"]:
        parents[target].add(source)
    for goal_action in case["achieves"]:
        closure = {goal_action}
        pending = [goal_action]
        while pending:
            unseen = parents[pending.pop()] - closure
            closure.update(unseen)
            pending.extend(sorted(unseen))
        dependencies = {
            action: sorted(parents[action])
            for action in case["actions"]
            if action in closure
        }
        try:
            return list(TopologicalSorter(dependencies).static_order())
        except CycleError:
            continue
    return []


def checkout_snapshot(root: Path) -> dict[str, Any]:
    """Record the commit and tracked, staged, and untracked working-tree changes."""
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    status = subprocess.check_output(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=root,
        text=True,
    ).splitlines()
    return {"revision": revision, "dirty": bool(status), "status": status}


def installed_versions() -> dict[str, JsonValue]:
    """An unavailable component dependency must not prevent finalization."""
    packages: dict[str, JsonValue] = {}
    for name in ("pydantic", "networkx"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return packages


class ComponentRun:
    """Record case material and the shared, immutable comparison contract."""

    def __init__(self, output: Path, corpus_path: Path, sophia_dir: Path) -> None:
        self.root = output
        self.artifacts: list[ArtifactReference] = []
        self.cases: list[CaseResult] = []
        self.corpus = json.loads(corpus_path.read_text())
        self.started_at = datetime.now(UTC)
        self.sophia_dir = sophia_dir
        self.foundry_dir = Path(__file__).resolve().parents[2]
        self.checkouts = {
            "logos": self.foundry_dir,
            "sophia": self.sophia_dir,
        }
        self.source_snapshots = {
            name: checkout_snapshot(root) for name, root in self.checkouts.items()
        }
        self.revisions = {
            name: snapshot["revision"]
            for name, snapshot in self.source_snapshots.items()
        }
        self.source_hashes: dict[str, JsonValue] = {}
        for name in (
            "planner/planner.py",
            "cwm_a/state_service.py",
            "knowledge_graph/graph.py",
            "knowledge_graph/node.py",
            "knowledge_graph/edge.py",
        ):
            try:
                self.source_hashes[name] = sha256(sophia_dir / "src" / "sophia" / name)
            except OSError:
                self.source_hashes[name] = None
        self.packages = installed_versions()
        self.run_id = str(uuid4())
        output.mkdir(parents=True, exist_ok=False)
        corpus_copy = output / "corpus.json"
        corpus_copy.write_bytes(corpus_path.read_bytes())
        self.artifacts.append(
            ArtifactReference.model_validate(artifact_reference(output, corpus_copy))
        )

    def record(
        self,
        *,
        case_id: str,
        family: str,
        capability: str,
        intervention: str,
        expected: Any,
        observed: Any,
        evidence: Any,
        outcome: str,
        elapsed: float,
        reason: str | None = None,
    ) -> None:
        if not re.fullmatch(r"[a-z0-9-]+", case_id):
            raise ValueError("invalid component case identity")
        path = self.root / "cases" / f"{case_id}-{intervention}.json"
        write_json(path, evidence)
        reference = ArtifactReference.model_validate(
            artifact_reference(self.root, path)
        )
        self.artifacts.append(reference)
        self.cases.append(
            CaseResult.model_validate(
                {
                    "case_id": case_id,
                    "family_id": family,
                    "capability_id": capability,
                    "intervention": intervention,
                    "outcome": outcome,
                    "reason": reason,
                    "expected": expected,
                    "observed": observed,
                    "measurements": (
                        []
                        if outcome == "unmeasured"
                        else [
                            Measurement(
                                name="component_roundtrip",
                                value=elapsed,
                                unit="seconds",
                            )
                        ]
                    ),
                    "evidence": [
                        EvidenceReference(
                            kind="artifact", id=reference.id, digest=reference.sha256
                        )
                    ],
                }
            )
        )

    def finish(self, status: str) -> None:
        corpus_copy = self.root / "corpus.json"
        source_checkouts: dict[str, JsonValue] = {}
        for name, root in self.checkouts.items():
            try:
                final_snapshot = checkout_snapshot(root)
            except (OSError, subprocess.CalledProcessError) as error:
                final_snapshot = {"error": f"{type(error).__name__}: {error}"}
            source_checkouts[name] = {
                "initial": self.source_snapshots[name],
                "final": final_snapshot,
            }
        manifest = RunManifest(
            run_id=self.run_id,
            corpus_version=self.corpus["corpus_version"],
            protocol_version=self.corpus["protocol_version"],
            profile="ordinary-component",
            started_at=self.started_at,
            completed_at=datetime.now(UTC),
            revisions=self.revisions,
            artifacts=tuple(self.artifacts),
            settings={
                "corpus_sha256": sha256(corpus_copy),
                "harness_sha256": sha256(Path(__file__)),
                "sophia_source_sha256": self.source_hashes,
                "source_checkouts": source_checkouts,
                "platform": platform.platform(),
                "packages": self.packages,
                "run_status": status,
                "scope": "direct Planner and CWMAStateService component calls; supplied graph and state inputs",
                "independence": "fresh planner graph for each case, alternative order variants share a family; one sequential state history",
            },
        )
        run = BaselineRun(manifest=manifest, cases=tuple(self.cases))
        write_json(self.root / "baseline.json", run.model_dump(mode="json"))
        write_json(self.root / "manifest.json", manifest.model_dump(mode="json"))


def run_planning(run: ComponentRun, setup_error: str | None = None) -> bool:
    graph_module = planner_module = None
    if setup_error is None:
        try:
            graph_module = importlib.import_module("sophia.knowledge_graph")
            planner_module = importlib.import_module("sophia.planner")
        except Exception as error:
            setup_error = f"{type(error).__name__}: {error}"
    complete = setup_error is None
    for case in run.corpus["planning"]:
        expected = case["expected_paths"]
        for intervention in ("actual", "topological-control"):
            if intervention == "actual" and setup_error is not None:
                run.record(
                    case_id=case["id"],
                    family=case["family"],
                    capability="planning.graph",
                    intervention=intervention,
                    expected=expected,
                    observed=None,
                    evidence={"fixture": case, "setup_error": setup_error},
                    outcome="unmeasured",
                    elapsed=0.0,
                    reason=f"Planning component setup failed: {setup_error}",
                )
                continue
            started = perf_counter()
            observed: Any
            evidence: dict[str, Any]
            try:
                if intervention == "actual":
                    assert graph_module is not None and planner_module is not None
                    graph = graph_module.KnowledgeGraph()
                    for action in case["actions"]:
                        graph.add_node(
                            graph_module.Node(uuid=action, name=action, type="action")
                        )
                    graph.add_node(
                        graph_module.Node(uuid="goal", name="goal", type="state")
                    )
                    for source, target in case["enables"]:
                        graph.add_edge(
                            graph_module.Edge(
                                source=source, target=target, relation="ENABLES"
                            )
                        )
                    for source in case["achieves"]:
                        graph.add_edge(
                            graph_module.Edge(
                                source=source,
                                target="goal",
                                relation="ACHIEVES",
                                properties={"state": "goal"},
                            )
                        )
                    steps = planner_module.Planner(graph).plan({"target_state": "goal"})
                    observed = [step["id"] for step in steps]
                    valid_actions = all(step["type"] == "action" for step in steps)
                else:
                    observed = topological_control(case)
                    steps = observed
                    valid_actions = True
                outcome = (
                    "failed"
                    if observed not in expected or not valid_actions
                    else ("passed" if observed else "abstained")
                )
                evidence = {
                    "fixture": case,
                    "steps": steps,
                    "all_action_steps": valid_actions,
                }
            except Exception as error:
                complete = False
                observed = None
                outcome = "error"
                evidence = {
                    "fixture": case,
                    "error": f"{type(error).__name__}: {error}",
                }
            run.record(
                case_id=case["id"],
                family=case["family"],
                capability="planning.graph",
                intervention=intervention,
                expected=expected,
                observed=observed,
                evidence=evidence,
                outcome=outcome,
                elapsed=perf_counter() - started,
            )
    return complete


def entity_observation(
    diff: dict[str, Any], snapshot: dict[str, Any]
) -> dict[str, Any]:
    """Retain the actual diff, including absent optional property-change details."""
    observed = {key: diff[key] for key in ("operation", "before", "after")}
    changed_properties = diff["changed_properties"]
    observed["changed_properties"] = (
        sorted(changed_properties) if changed_properties is not None else None
    )
    observed["snapshot"] = snapshot
    return observed


def run_state(run: ComponentRun, setup_error: str | None = None) -> bool:
    service = None
    if setup_error is None:
        try:
            service = importlib.import_module("sophia.cwm_a").CWMAStateService(
                source="qualification"
            )
        except Exception as error:
            setup_error = f"{type(error).__name__}: {error}"
    complete = setup_error is None
    control_properties: dict[str, Any] | None = None
    for case in run.corpus["state"]:
        started = perf_counter()
        expected = case["expected"]
        observed: Any
        evidence: dict[str, Any]
        reason = None
        if not complete:
            observed = None
            reason = (
                f"State component setup failed: {setup_error}"
                if setup_error is not None
                else "Earlier state operation failed"
            )
            evidence = {"fixture": case, "reason": reason}
            outcome = "unmeasured"
        else:
            assert service is not None
            state = None
            try:
                if case["operation"] == "delete":
                    state = service.emit_entity_deletion("sample", "object")
                else:
                    state = service.emit_entity_update(
                        "sample", "object", case["properties"]
                    )
                (diff,) = state.data["entities"]
                observed = entity_observation(diff, service.get_snapshot())
                provenance = (
                    state.model_type == "CWM_A"
                    and state.data["source"] == "qualification"
                    and state.data["derivation"] == "observed"
                )
                evidence = {
                    "fixture": case,
                    "state": state.model_dump(mode="json"),
                    "snapshot": observed["snapshot"],
                    "provenance_matches": provenance,
                }
                outcome = "passed" if observed == expected and provenance else "failed"
            except Exception as error:
                complete = False
                observed = None
                evidence = {
                    "fixture": case,
                    "error": f"{type(error).__name__}: {error}",
                    "state": (
                        state.model_dump(mode="json") if state is not None else None
                    ),
                }
                outcome = "error"
        run.record(
            case_id=case["id"],
            family="state-history",
            capability="world.state",
            intervention="actual",
            expected=expected,
            observed=observed,
            evidence=evidence,
            outcome=outcome,
            elapsed=perf_counter() - started,
            reason=reason,
        )
        started = perf_counter()
        before = control_properties
        if case["operation"] == "delete":
            control_properties = None
            operation = "delete"
            changed: list[str] | None = None
        else:
            control_properties = case["properties"].copy()
            operation = "create" if before is None else "update"
            previous = before or {}
            changed = sorted(
                key
                for key in previous.keys() | control_properties.keys()
                if previous.get(key) != control_properties.get(key)
            )
        control_observed = {
            "operation": operation,
            "before": before,
            "after": control_properties,
            "changed_properties": changed,
            "snapshot": (
                {}
                if control_properties is None
                else {"entity:sample": control_properties}
            ),
        }
        run.record(
            case_id=case["id"],
            family="state-history",
            capability="world.state",
            intervention="dictionary-control",
            expected=expected,
            observed=control_observed,
            evidence={"fixture": case, "result": control_observed},
            outcome="passed" if control_observed == expected else "failed",
            elapsed=perf_counter() - started,
        )
    return complete


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sophia-dir", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sophia_dir = args.sophia_dir.resolve(strict=True)
    run = ComponentRun(args.output, args.corpus, sophia_dir)
    sys.path.insert(0, str(sophia_dir / "src"))
    complete = False
    try:
        setup_error = None
        try:
            module = importlib.import_module("sophia")
            if module.__file__ is None or not Path(
                module.__file__
            ).resolve().is_relative_to(sophia_dir / "src"):
                raise RuntimeError("Sophia import does not match selected source")
        except Exception as error:
            setup_error = f"{type(error).__name__}: {error}"
        planning_complete = run_planning(run, setup_error)
        state_complete = run_state(run, setup_error)
        complete = planning_complete and state_complete
    finally:
        run.finish("complete" if complete else "incomplete")
    print(f"Recorded {len(run.cases)} outcomes in {run.root}")
    if not complete:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
