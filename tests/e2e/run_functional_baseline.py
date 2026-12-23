"""Run an immutable functional baseline against an explicitly disposable stack."""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4, uuid5

import httpx
import pytest

from tests.e2e.cognitive_loop_support import (
    DEAD,
    PENDING,
    PROCESSING,
    ConnectedLoop,
    Occurrence,
)
from tests.e2e.functional_baseline import (
    ACK,
    CORPUS_PATH,
    MODEL,
    ORDINARY,
    QUESTION,
    Corpus,
    Family,
    Step,
    artifact_reference,
    binding_control,
    case_result,
    compare_runs,
    direct_payload,
    embedding_axes,
    load_corpus,
    now,
    provider_messages,
    score_reply,
    score_selection,
    sha256,
    write_json,
)


@dataclass(frozen=True)
class Observation:
    proposal: Occurrence
    annotation: Occurrence
    query: Occurrence
    events: tuple[Occurrence, ...]
    context: list[dict]
    measurements: list[dict]
    request_payload: dict | None = None
    response_payload: dict | None = None
    provider_input: dict | None = None
    reply: str | None = None
    generation: str | None = None


def measure(name: str, value: float, unit: str = "seconds") -> dict:
    return {"name": name, "value": value, "unit": unit}


def unique_event(events: list[Occurrence], role: str, source_id: str) -> Occurrence:
    [selected] = [
        event
        for event in events
        if event.experience["role"] == role
        and source_id in event.experience["related_event_ids"]
    ]
    return selected


class ControlledSource:
    """The normal dev-only direct-proposal path with controlled graph identities."""

    def __init__(self, loop: ConnectedLoop, corpus: Corpus, run_id: UUID) -> None:
        self.loop = loop
        self.run_id = run_id
        self.dimension = int(os.getenv("LOGOS_EMBEDDING_DIM", "384"))
        self.axes = embedding_axes(corpus, self.dimension)

    def submit(self, family: Family, step: Step, conversation: str) -> Observation:
        request = str(
            uuid5(self.run_id, f"request:{family.family_id}:{step.request_slot}")
        )
        event = str(uuid5(self.run_id, f"event:{family.family_id}:{step.id}"))
        payload = direct_payload(
            step,
            self.axes,
            self.dimension,
            conversation,
            request,
            event,
            datetime.now(UTC),
        )
        self.loop.update()
        before = self.loop.sequence
        started = time.monotonic()
        response = httpx.post(
            f"{self.loop.sophia}/ingest/hermes_proposal",
            json=payload,
            timeout=120,
            trust_env=False,
        )
        response.raise_for_status()
        elapsed = time.monotonic() - started
        result = response.json()
        assert response.status_code == 201 and result["proposal_id"] == event
        assert result["status"] == "accepted"
        self.loop.update()
        events = [
            item
            for item in self.loop.events.values()
            if item.sequence > before
            and item.experience["conversation_id"] == conversation
            and item.experience["request_id"] == request
        ]
        [proposal] = [item for item in events if item.experience["event_id"] == event]
        graph = unique_event(events, "graph_annotation", event)
        annotation = unique_event(
            events, "graph_bound_annotation", graph.experience["event_id"]
        )
        query = unique_event(
            events, "association_query", annotation.experience["event_id"]
        )
        assert len(events) == 4
        assert annotation.experience["related_event_ids"] == [
            event,
            graph.experience["event_id"],
        ]
        assert (
            annotation.experience["content"]["proposal"]
            == proposal.experience["content"]["payload"]
        )
        assert (
            annotation.experience["content"]["graph_result"]
            == graph.experience["content"]["result"]
        )
        assert proposal.experience["content"]["payload"]["raw_text"] == step.text
        return Observation(
            proposal,
            annotation,
            query,
            tuple(events),
            result["relevant_context"],
            [measure("direct_proposal_roundtrip", elapsed)],
            request_payload=payload,
            response_payload=result,
        )


class ModelSource:
    """Exercise normal Hermes/Apollo delivery using the actual configured provider."""

    def __init__(self, loop: ConnectedLoop) -> None:
        self.loop = loop

    def submit(
        self, family: Family, step: Step, conversation: str, instruction: str = ACK
    ) -> Observation:
        turn = self.loop.send(
            conversation,
            step.text,
            instruction=instruction,
            via_apollo=True,
            max_tokens=12 if instruction == ACK else 24,
            require_proposals=False,
        )
        # A real extraction failure is an observed outcome, not a missing
        # successful selection. Capture the raw turn before evaluating it.
        if "user" not in turn.queries:
            raise ExtractionUnavailable(asdict(turn))
        return Observation(
            turn.proposals["user"],
            turn.annotations["user"],
            turn.queries["user"],
            turn.events,
            turn.context,
            [
                measure("foreground_reply", turn.reply_seconds),
                measure("delivery_completion", turn.delivery_seconds),
            ],
            provider_input=turn.provider_input.experience["content"]["payload"],
            reply=turn.reply,
            generation=turn.generation,
        )


class ExtractionUnavailable(Exception):
    def __init__(self, turn: dict) -> None:
        super().__init__("no user association query after actual extraction")
        self.turn = turn


def evidence_ref(
    event: Occurrence, kind: str = "occurrence", relation: str | None = None
) -> dict:
    return {
        "kind": kind,
        "id": event.experience["event_id"],
        "life_id": event.experience["life_id"],
        "digest": event.receipt["whole_digest"],
        "relation": relation,
    }


def validate_evidence(
    result: dict, observation: Observation, events: list[Occurrence]
) -> list[str]:
    """Challenge actual source attachments independently of expected semantic answers."""
    errors = []
    retained = {event.experience["event_id"]: event for event in events}
    proposal, annotation = observation.proposal, observation.annotation
    eligible = {}
    required = annotation.experience["content"]["bindings"]
    if result.get("cues") != required:
        errors.append("query cues disagree with retained graph bindings")
    for item in result["evidence"]:
        event = retained.get(item["event_id"])
        if event is None:
            errors.append(f"unretained evidence {item['event_id']}")
            continue
        if (
            event.sequence >= proposal.sequence
            or event.experience["request_id"] == proposal.experience["request_id"]
            or event.experience["conversation_id"]
            != proposal.experience["conversation_id"]
            or event.experience["role"] != "graph_bound_annotation"
        ):
            errors.append(f"out-of-scope evidence {item['event_id']}")
            continue
        # Production validates full immutable GraphBindingRef identity, so a
        # matching label or node UUID alone cannot establish an exact cue.
        if not all(cue in event.experience["content"]["bindings"] for cue in required):
            errors.append(f"missing required graph cues for {item['event_id']}")
            continue
        source_id = event.experience["content"]["proposal_event_id"]
        if (
            item.get("proposal_event_id") != source_id
            or event.sequence != item["sequence"]
        ):
            errors.append(f"wrong source attachment {item['event_id']}")
        for key in ("whole_digest", "material_members_digest", "cue_members_digest"):
            if item[key] != event.receipt[key]:
                errors.append(f"{key} mismatch for {item['event_id']}")
        eligible[item["event_id"]] = event
    if len({item["event_id"] for item in result["evidence"]}) != len(
        result["evidence"]
    ):
        errors.append("duplicate evidence identity")
    if result["matched_count"] < len(eligible):
        errors.append("eligible count exceeds recalled count")
    contribution = result.get("contribution")
    if result["status"] == "accepted":
        selected = result.get("associated")
        source = (
            eligible.get(contribution["annotation_event_id"]) if contribution else None
        )
        if source is None or selected is None or contribution is None:
            errors.append("accepted association without eligible supporting evidence")
        else:
            original = retained.get(source.experience["content"]["proposal_event_id"])
            if (
                original is None
                or original.experience["event_id"] != contribution["event_id"]
                or source.receipt["whole_digest"] != contribution["whole_digest"]
                or source.sequence != contribution["sequence"]
                or original.experience["content"]["payload"]["raw_text"]
                != contribution["text"]
                or selected not in source.experience["content"]["bindings"]
                or selected in annotation.experience["content"]["bindings"]
            ):
                errors.append(
                    "selected contribution disagrees with actual supporting material"
                )
            source_observations = [
                retained[event_id]
                for event_id in (
                    original.experience["related_event_ids"] if original else []
                )
                if event_id in retained
                and retained[event_id].experience["kind"] == "observation"
            ]
            if (
                original is not None
                and original.experience["content"]["payload"].get("llm_provider")
                != "test"
                and not source_observations
            ):
                errors.append(
                    "supporting provider proposal has no retained originating observation"
                )
            for source_observation in source_observations:
                if (
                    source_observation.experience["content"]["payload"]["text"]
                    != contribution["text"]
                    or source_observation.experience["request_id"]
                    != source.experience["request_id"]
                    or source_observation.experience["conversation_id"]
                    != source.experience["conversation_id"]
                ):
                    errors.append(
                        "decoded contribution disagrees with originating observation"
                    )
            supporting = sum(
                selected in event.experience["content"]["bindings"]
                for event in eligible.values()
            )
            if result["supporting_count"] != supporting:
                errors.append(
                    "reported supporting count disagrees with retained bindings"
                )
    elif result.get("associated") is not None or contribution is not None:
        errors.append("declined association contains a selected contribution")
    return errors


def observe_identity(
    step: Step, observation: Observation, known: dict[str, str]
) -> dict:
    refs = observation.annotation.experience["content"]["bindings"]
    names = {ref["name"].casefold(): ref["node_uuid"] for ref in refs}
    expected = {name.casefold() for name in step.mentions}
    previous = {name: known[name] for name in names if name in known}
    unstable = sorted(name for name in previous if previous[name] != names[name])
    aliases = sorted(
        name
        for name, node in names.items()
        if any(earlier != name and uid == node for earlier, uid in known.items())
    )
    known.update(names)
    errors = {
        "missing": sorted(expected - names.keys()),
        "extra": sorted(names.keys() - expected),
        "unstable": unstable,
        "aliases": aliases,
    }
    return {
        "names_to_nodes": names,
        "expected_names": sorted(expected),
        "bindings_complete": observation.annotation.experience["content"][
            "bindings_complete"
        ],
        "errors": errors,
        "correct": (
            not any(errors.values())
            and len(set(names.values())) == len(names)
            and observation.annotation.experience["content"]["bindings_complete"]
        ),
    }


class RunRecorder:
    def __init__(
        self,
        output: Path,
        corpus_path: Path,
        identity_path: Path,
        profile: str,
        run_id: UUID,
        selected_families: list[str],
    ) -> None:
        self.root = output
        self.artifacts: list[dict] = []
        self.cases: list[dict] = []
        corpus = load_corpus(corpus_path)
        identity = json.loads(identity_path.read_text())
        revisions = identity.get("revisions") or {
            name: source["commit"]
            for name, source in identity.get("service_sources", {}).items()
        }
        if not all(
            name in revisions for name in ("logos", "sophia", "hermes", "apollo")
        ):
            raise ValueError(
                "identity manifest must identify the actual four service revisions"
            )
        if not all(isinstance(value, str) and value for value in revisions.values()):
            raise ValueError("revisions must be nonempty strings")
        self.root.mkdir(parents=True, exist_ok=False)
        # Preserve frozen source files exactly, without exposing the provided
        # identity manifest or its grading data to any running service.
        for name, source in (
            ("corpus.json", corpus_path),
            ("identity.json", identity_path),
        ):
            destination = self.root / name
            with destination.open("xb") as writer:
                writer.write(source.read_bytes())
            self.artifacts.append(artifact_reference(self.root, destination))
        commit: str | None
        dirty: bool | None
        try:
            commit = subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
            ).strip()
            dirty = bool(
                subprocess.check_output(
                    ["git", "status", "--porcelain"],
                    cwd=Path(__file__).resolve().parents[2],
                ).strip()
            )
        except (OSError, subprocess.CalledProcessError):
            commit, dirty = None, None
        harness_packages: dict[str, str | None] = {}
        for name in ("logos-foundry", "cliste-core", "cliste-codecs", "torch"):
            try:
                harness_packages[name] = version(name)
            except PackageNotFoundError:
                harness_packages[name] = None
        self.manifest: dict[str, Any] = {
            "schema_version": 1,
            "run_id": str(run_id),
            "corpus_version": corpus.corpus_version,
            "protocol_version": corpus.protocol_version,
            "profile": profile,
            "started_at": now(),
            "completed_at": None,
            "revisions": revisions,
            "artifacts": [],
            "settings": {
                "corpus_sha256": sha256(corpus_path),
                "family_ids": selected_families,
                "seed": corpus.seed,
                "identity_provenance": "supplied preparation manifest",
                "harness_commit": commit,
                "harness_dirty": dirty,
                "harness_source_sha256": {
                    file.name: sha256(file)
                    for file in (
                        Path(__file__).resolve(),
                        Path(__file__).with_name("functional_baseline.py"),
                        Path(__file__).with_name("cognitive_loop_support.py"),
                    )
                },
                "harness_packages": harness_packages,
                "platform": platform.platform(),
                "model": os.getenv("LOGOS_E2E_LLM_MODEL") if profile == MODEL else None,
                "provider": (
                    os.getenv("LOGOS_E2E_LLM_PROVIDER") if profile == MODEL else None
                ),
                "provider_replay_host": urlsplit(
                    os.getenv("LOGOS_E2E_PROVIDER_URL", "")
                ).hostname,
                "embedding_dimension": int(os.getenv("LOGOS_EMBEDDING_DIM", "384")),
                "stage_capture": "independent test-store readback and actual endpoint responses",
                "independence": "distinct fictional families sharing one disposable life and graph",
            },
        }
        self.record("manifest-start.json", self.manifest)

    def record(self, path: str, value: object) -> dict:
        destination = self.root / path
        write_json(destination, value)
        reference = artifact_reference(self.root, destination)
        self.artifacts.append(reference)
        return {
            "kind": "artifact",
            "id": reference["id"],
            "digest": reference["sha256"],
        }

    def finish(self, status: str) -> None:
        self.manifest["completed_at"] = now()
        self.manifest["settings"]["run_status"] = status
        self.manifest["artifacts"] = list(self.artifacts)
        write_json(self.root / "manifest.json", self.manifest)
        write_json(
            self.root / "baseline.json",
            {"schema_version": 1, "manifest": self.manifest, "cases": self.cases},
        )
        counts = Counter(
            (row["capability_id"], row["intervention"], row["outcome"])
            for row in self.cases
        )
        families: dict[tuple[str, str, str], set[str]] = {}
        for row in self.cases:
            key = (row["capability_id"], row["intervention"], row["outcome"])
            families.setdefault(key, set()).add(row["family_id"])
        with (self.root / "report.md").open("x", encoding="utf-8") as report:
            report.write(f"# Functional baseline {self.manifest['run_id']}\n\n")
            report.write(
                f"Profile `{self.manifest['profile']}`. Run status {status}. "
                "Cases are grouped by their independent fictional family; counts are "
                "decisions/occurrences, with shared graph and life.\n\n"
            )
            report.write(
                "| Capability | Intervention | Outcome | Cases | Families represented |\n"
                "| --- | --- | --- | ---: | ---: |\n"
            )
            for (capability, arm, outcome), count in sorted(counts.items()):
                report.write(
                    f"| {capability} | {arm} | {outcome} | {count} | {len(families[capability, arm, outcome])} |\n"
                )
            report.write("\n## Non-passing and unmeasured cases\n\n")
            for case in self.cases:
                if case["outcome"] not in {"passed", "abstained"}:
                    report.write(
                        f"- {case['case_id']} · {case['capability_id']} · {case['intervention']} · "
                        f"{case['outcome']} · {case['reason'] or 'See case evidence.'}\n"
                    )
            report.write(
                "\nStructured outcomes, expected values, actual inputs, selected evidence, "
                "provider replays, errors and measurements are in baseline.json and the "
                "referenced case artifacts. Operational trace counts and peak resource "
                "samples are unmeasured in this initial attached profile.\n"
            )


def provider_replay(actual: dict, intervention: str) -> dict:
    """Replay each arm independently at the explicitly configured provider endpoint."""
    messages = provider_messages(actual, intervention)
    endpoint = os.getenv("LOGOS_E2E_PROVIDER_URL")
    if not endpoint:
        return {
            "status": "unmeasured",
            "reason": "provider replay endpoint not configured",
            "messages": messages,
        }
    # This is an independently configured replay route, whose identity must
    # be recorded with the supplied runtime preparation manifest.
    headers = {}
    if key := os.getenv("LOGOS_E2E_PROVIDER_API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    payload = {key: actual[key] for key in ("model", "temperature", "max_tokens")}
    payload["messages"] = messages
    started = time.monotonic()
    response = httpx.post(
        endpoint, headers=headers, json=payload, timeout=120, trust_env=False
    )
    response.raise_for_status()
    return {
        "status": "completed",
        "request": payload,
        "reply": response.json()["choices"][0]["message"]["content"],
        "seconds": time.monotonic() - started,
        "endpoint_host": urlsplit(endpoint).hostname,
    }


def record_probe(
    recorder: RunRecorder,
    family: Family,
    step: Step,
    observation: Observation,
    events: list[Occurrence],
    ref: dict,
    prior_ack_violations: list[str],
) -> None:
    expected = step.expected
    assert expected is not None
    result = observation.query.experience["content"]
    selected = result.get("associated")
    observed = {
        "status": result["status"],
        "name": selected["name"] if selected else None,
        "matched_count": result["matched_count"],
        "eligible_count": len(result["evidence"]),
        "supporting_count": result["supporting_count"],
        "earlier_nonneutral_acknowledgments": list(prior_ack_violations),
    }
    errors = validate_evidence(result, observation, events)
    lookup = binding_control(events, observation.proposal, observation.annotation)
    source_refs = [ref, evidence_ref(observation.query, relation="recorded_decision")]
    source_by_id = {event.experience["event_id"]: event for event in events}
    source_refs.extend(
        evidence_ref(source_by_id[item["event_id"]], relation="reported_support")
        for item in result["evidence"]
        if item["event_id"] in source_by_id
    )
    recorder.cases.append(
        case_result(
            family,
            step,
            "association.shared_mention",
            "actual-selection",
            "integrity_violation" if errors else score_selection(expected, observed),
            expected.model_dump(),
            {
                **observed,
                "attachment_errors": errors,
                "corrected_proposition": step.corrected_proposition,
            },
            reason="; ".join(errors) if errors else result.get("reason"),
            measurements=observation.measurements,
            evidence=source_refs,
        )
    )
    for arm, choice in lookup["decisions"].items():
        recorder.cases.append(
            case_result(
                family,
                step,
                "association.shared_mention",
                arm,
                score_selection(expected, choice),
                expected.model_dump(),
                {
                    **choice,
                    "scope_count": lookup["scope_count"],
                    "eligible_event_ids": lookup["eligible_event_ids"],
                    "distinct_extra_count": lookup["distinct_extra_count"],
                    "candidates": lookup["candidates"],
                    "support_counts": lookup["support_counts"],
                    "live_binding_revalidation": "unmeasured",
                },
                evidence=source_refs,
            )
        )


def record_consumption(
    recorder: RunRecorder,
    family: Family,
    step: Step,
    query: Observation,
    followup: Observation,
    ref: dict,
) -> None:
    expected = step.expected
    actual = followup.provider_input
    assert expected is not None and actual is not None and followup.reply is not None
    consumed = [item for item in actual["context"] if item.get("kind") == "association"]
    pre_provider = provider_messages(actual, "neither")
    overlap = [
        target
        for target in [expected.name, step.corrected_proposition]
        if target
        and any(
            target.casefold() in message["content"].casefold()
            for message in pre_provider
        )
    ]
    expected_context = list(query.context)
    context_link_correct = (
        actual.get("context_generation") == query.generation
        and actual.get("context") == expected_context
    )
    observed = {
        "reply": followup.reply,
        "context_status": actual.get("context_status"),
        "consumed_generation": actual.get("context_generation"),
        "expected_generation": query.generation,
        "context_link_correct": context_link_correct,
        "consumed_association_names": [item.get("name") for item in consumed],
        "target_in_noncontext_input": overlap,
        "corrected_proposition": step.corrected_proposition,
    }
    recorder.cases.append(
        case_result(
            family,
            step,
            "context.use",
            "connected",
            (
                "integrity_violation"
                if not context_link_correct
                else score_reply(expected, followup.reply)
            ),
            expected.model_dump(),
            observed,
            measurements=followup.measurements,
            evidence=[ref],
        )
    )
    for arm in ("combined", "hcg-only", "association-only", "neither"):
        try:
            replay = provider_replay(actual, arm)
            status = replay["status"]
            outcome = (
                score_reply(expected, replay["reply"])
                if status == "completed"
                else "unmeasured"
            )
            messages = provider_messages(actual, arm)
            replay["target_in_prepared_messages"] = [
                target
                for target in (expected.name, step.corrected_proposition)
                if target
                and any(
                    target.casefold() in msg["content"].casefold() for msg in messages
                )
            ]
        except (Exception, pytest.fail.Exception) as error:
            replay = {"status": "error", "error": f"{type(error).__name__}: {error}"}
            outcome = "error"
        replay_ref = recorder.record(
            f"cases/{family.family_id}/{step.id}-replay-{arm}.json", replay
        )
        recorder.cases.append(
            case_result(
                family,
                step,
                "context.use",
                f"provider-replay-{arm}",
                outcome,
                expected.model_dump(),
                {k: v for k, v in replay.items() if k not in {"request", "messages"}},
                reason=replay.get("reason") or replay.get("error"),
                measurements=(
                    [measure("provider_replay", replay["seconds"])]
                    if "seconds" in replay
                    else []
                ),
                evidence=[ref, replay_ref],
            )
        )


def mark_unmeasured(
    recorder: RunRecorder, family: Family, step: Step, reason: str
) -> None:
    expected_cases: list[tuple[str, str, object]] = [
        ("experience.admission", "actual", "correlated committed journal receipts"),
        ("graph.correspondence", "actual", sorted(step.mentions)),
    ]
    if step.expected is not None:
        for arm in (
            "actual-selection",
            "exact-set",
            "first",
            "last",
            "frequency",
            "lexical",
        ):
            expected_cases.append(
                ("association.shared_mention", arm, step.expected.model_dump())
            )
        expected_cases.append(("context.use", "connected", step.expected.model_dump()))
        if recorder.manifest["profile"] == MODEL:
            for arm in ("combined", "hcg-only", "association-only", "neither"):
                expected_cases.append(
                    (
                        "context.use",
                        f"provider-replay-{arm}",
                        step.expected.model_dump(),
                    )
                )
    existing = {
        (case["case_id"], case["capability_id"], case["intervention"])
        for case in recorder.cases
    }
    for capability, arm, expected in expected_cases:
        if (f"{family.family_id}.{step.id}", capability, arm) not in existing:
            recorder.cases.append(
                case_result(
                    family,
                    step,
                    capability,
                    arm,
                    "unmeasured",
                    expected,
                    None,
                    reason=reason,
                )
            )


def run_family(
    recorder: RunRecorder,
    family: Family,
    source: ControlledSource | ModelSource,
    run_id: UUID,
) -> bool:
    """Run one family; preserve failures and withhold dependent cases after interruption."""
    known: dict[str, str] = {}
    prior_ack_violations: list[str] = []
    aborted = False
    for step in family.steps:
        if aborted:
            mark_unmeasured(
                recorder, family, step, "earlier family step could not be observed"
            )
            continue
        conversation = str(
            uuid5(run_id, f"conversation:{family.family_id}:{step.conversation}")
        )
        before = source.loop.sequence
        try:
            observation = source.submit(family, step, conversation)
        except (Exception, pytest.fail.Exception) as error:
            failure: dict[str, Any] = {"error": f"{type(error).__name__}: {error}"}
            if isinstance(error, ExtractionUnavailable):
                failure["actual_turn"] = error.turn
            try:
                source.loop.update()
                failure["events_since_step"] = [
                    asdict(event)
                    for event in source.loop.events.values()
                    if event.sequence > before
                ]
            except (Exception, pytest.fail.Exception) as observation_error:
                failure["read_error"] = (
                    f"{type(observation_error).__name__}: {observation_error}"
                )
            ref = recorder.record(
                f"cases/{family.family_id}/{step.id}-error.json", failure
            )
            recorder.cases.append(
                case_result(
                    family,
                    step,
                    "interaction.delivery",
                    "actual",
                    "error",
                    "complete observed proposal",
                    failure["error"],
                    evidence=[ref],
                )
            )
            mark_unmeasured(recorder, family, step, failure["error"])
            aborted = True
            continue
        identity = observe_identity(step, observation, known)
        ref = recorder.record(
            f"cases/{family.family_id}/{step.id}.json",
            {
                "actual": asdict(observation),
                "correspondence": identity,
                "neutral_ack_observed": (
                    observation.reply.strip().casefold().rstrip(".!?") == "ok"
                    if observation.reply is not None
                    else None
                ),
            },
        )
        recorder.cases.append(
            case_result(
                family,
                step,
                "experience.admission",
                "actual",
                "passed",
                "correlated committed journal receipts",
                {
                    "verified_receipts": len(observation.events),
                    "checkpoint_readback": "separate run result",
                },
                evidence=[ref],
            )
        )
        recorder.cases.append(
            case_result(
                family,
                step,
                "graph.correspondence",
                "actual",
                "passed" if identity["correct"] else "failed",
                sorted(step.mentions),
                identity,
                evidence=[ref],
            )
        )
        if (
            observation.reply is not None
            and observation.reply.strip().casefold().rstrip(".!?") != "ok"
        ):
            prior_ack_violations.append(observation.proposal.experience["event_id"])
        if step.expected is None:
            continue
        record_probe(
            recorder,
            family,
            step,
            observation,
            list(source.loop.events.values()),
            ref,
            prior_ack_violations,
        )
        if isinstance(source, ControlledSource):
            recorder.cases.append(
                case_result(
                    family,
                    step,
                    "context.use",
                    "connected",
                    "unmeasured",
                    step.expected.model_dump(),
                    None,
                    reason="controlled direct proposal bypasses language generation",
                )
            )
            continue
        try:
            followup = source.submit(family, step, conversation, instruction=QUESTION)
            followup_ref = recorder.record(
                f"cases/{family.family_id}/{step.id}-followup.json", asdict(followup)
            )
            record_consumption(
                recorder, family, step, observation, followup, followup_ref
            )
        except (Exception, pytest.fail.Exception) as error:
            details: dict[str, Any] = {"error": f"{type(error).__name__}: {error}"}
            if isinstance(error, ExtractionUnavailable):
                details["actual_turn"] = error.turn
            error_ref = recorder.record(
                f"cases/{family.family_id}/{step.id}-followup-error.json", details
            )
            recorder.cases.append(
                case_result(
                    family,
                    step,
                    "context.use",
                    "connected",
                    "error",
                    step.expected.model_dump(),
                    details["error"],
                    evidence=[error_ref],
                )
            )
            mark_unmeasured(
                recorder, family, step, "provider follow-up could not be observed"
            )
            aborted = True
    return not aborted


def run(args: argparse.Namespace) -> int:
    if os.getenv("LOGOS_E2E_CLISTE") != "1":
        raise SystemExit("set LOGOS_E2E_CLISTE=1 for a marked disposable stack")
    if args.profile == MODEL and (
        os.getenv("LOGOS_E2E_ML") != "1"
        or os.getenv("LOGOS_E2E_LLM_PROVIDER") in {None, "", "echo", "mock"}
        or not os.getenv("LOGOS_E2E_LLM_MODEL")
    ):
        raise SystemExit(
            "model profile requires LOGOS_E2E_ML=1 and explicit provider/model"
        )
    if args.profile == ORDINARY and os.getenv("SOPHIA_ENABLE_DEV_ENDPOINTS") != "1":
        raise SystemExit(
            "controlled profile requires the explicit disposable dev endpoint mode"
        )
    corpus = load_corpus(args.corpus)
    requested = set(args.family or [family.family_id for family in corpus.families])
    if requested - {family.family_id for family in corpus.families}:
        raise SystemExit("unknown family selection")
    run_id = uuid4()
    recorder = RunRecorder(
        args.output, args.corpus, args.identity, args.profile, run_id, sorted(requested)
    )
    loop = None
    failures = False
    checkpoint: dict[str, Any] = {
        "status": "unmeasured",
        "reason": "checkpoint validation was not requested",
    }
    try:
        loop = ConnectedLoop()
        loop.preflight()
        if loop.sequence:
            raise RuntimeError("reference profile requires a fresh disposable life")
        source = (
            ControlledSource(loop, corpus, run_id)
            if args.profile == ORDINARY
            else ModelSource(loop)
        )
        for family in corpus.families:
            if family.family_id not in requested:
                continue
            if args.profile not in family.profiles:
                for step in family.steps:
                    mark_unmeasured(
                        recorder,
                        family,
                        step,
                        "fixture requires direct request identity control",
                    )
                continue
            if any(loop.redis.llen(queue) for queue in (PENDING, PROCESSING, DEAD)):
                failures = True
                for step in family.steps:
                    mark_unmeasured(
                        recorder,
                        family,
                        step,
                        "previous delivery has unresolved effects",
                    )
                continue
            failures |= not run_family(recorder, family, source, run_id)
        loop.update()
        queues = {name: loop.redis.llen(name) for name in (PENDING, PROCESSING, DEAD)}
        failures |= any(queues.values())
        recorder.record(
            "final-journal.json",
            {
                "life_id": loop.life,
                "sequence": loop.sequence,
                "occurrences": [asdict(event) for event in loop.events.values()],
                "queue_depths": queues,
            },
        )
        if args.verify_checkpoint and loop.events and not any(queues.values()):
            destination = recorder.root / "checkpoint.pt"
            sequence = loop.verify_checkpoint(list(loop.events.values()), destination)
            recorder.artifacts.append(
                artifact_reference(
                    recorder.root, destination, "application/octet-stream"
                )
            )
            checkpoint = {
                "status": "verified",
                "sequence": sequence,
                "verified_receipts": len(loop.events),
            }
        elif args.verify_checkpoint:
            failures = True
            checkpoint = {
                "status": "unmeasured",
                "reason": "no quiescent retained occurrences",
            }
    except (Exception, pytest.fail.Exception) as error:
        failures = True
        recorder.record("run-error.json", {"error": f"{type(error).__name__}: {error}"})
        if args.verify_checkpoint and checkpoint["status"] != "verified":
            checkpoint = {
                "status": "error",
                "reason": f"{type(error).__name__}: {error}",
            }
    finally:
        if loop:
            loop.close()
        failures |= any(
            case["outcome"] == "integrity_violation" for case in recorder.cases
        )
        for family in corpus.families:
            if family.family_id in requested:
                for step in family.steps:
                    mark_unmeasured(
                        recorder, family, step, "stage was not independently observed"
                    )
        checkpoint_ref = recorder.record("checkpoint-validation.json", checkpoint)
        recorder.cases.append(
            {
                "case_id": "run.checkpoint",
                "family_id": "run-level",
                "capability_id": "experience.continuity",
                "intervention": "checkpoint-readback",
                "outcome": {
                    "verified": "passed",
                    "unmeasured": "unmeasured",
                    "error": "error",
                }[checkpoint["status"]],
                "expected": "verify actual retained vectors against recorded receipt identities",
                "observed": checkpoint,
                "reason": checkpoint.get("reason"),
                "measurements": [],
                "evidence": [checkpoint_ref],
            }
        )
        recorder.finish("partial" if failures else "complete")
    return int(failures)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser(
        "freeze", help="freeze the checked-in corpus without running services"
    )
    freeze.add_argument("--output", type=Path, required=True)
    execute = commands.add_parser("run", help="observe the explicitly marked stack")
    execute.add_argument("--profile", choices=[ORDINARY, MODEL], required=True)
    execute.add_argument("--corpus", type=Path, default=CORPUS_PATH)
    execute.add_argument("--identity", type=Path, required=True)
    execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--family", action="append")
    execute.add_argument("--verify-checkpoint", action="store_true")
    compare = commands.add_parser(
        "compare", help="pair two immutable baseline artifacts"
    )
    compare.add_argument("--reference", type=Path, required=True)
    compare.add_argument("--candidate", type=Path, required=True)
    compare.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        load_corpus()
        with args.output.open("xb") as output:
            output.write(CORPUS_PATH.read_bytes())
        print(sha256(args.output))
    elif args.command == "compare":
        write_json(
            args.output,
            compare_runs(
                json.loads(args.reference.read_text()),
                json.loads(args.candidate.read_text()),
            ),
        )
    else:
        return run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
