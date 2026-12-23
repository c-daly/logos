"""Regression checks for baseline protocol, controls and result serialization."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import httpx
import pytest

from tests.e2e.cognitive_loop_support import Occurrence
from tests.e2e.functional_baseline import (
    ASSOCIATION_HEADING,
    CORPUS_PATH,
    ORDINARY,
    Family,
    artifact_reference,
    binding_control,
    case_result,
    compare_runs,
    direct_payload,
    embedding_axes,
    fixture_oracle,
    load_corpus,
    provider_messages,
    score_reply,
    score_selection,
    write_json,
)
from tests.e2e.project_functional_baseline import project
from tests.e2e.run_functional_baseline import (
    Observation,
    RunRecorder,
    mark_unmeasured,
    observe_identity,
    provider_replay,
    validate_evidence,
)

pytestmark = pytest.mark.unit


def _family(name: str) -> Family:
    return next(family for family in load_corpus().families if family.family_id == name)


def test_frozen_families_have_independent_names_and_defensible_probes():
    corpus = load_corpus()
    assert len(corpus.families) == 12
    count = 0
    for family in corpus.families:
        for index, step in enumerate(family.steps):
            if step.expected:
                count += 1
                assert fixture_oracle(step, family.steps[:index]) == step.expected
                if step.expected.name:
                    assert step.expected.name not in step.text
    assert count == 16
    assert _family("same-request").profiles == (ORDINARY,)
    correction = _family("correction").steps[-1]
    assert correction.expected.status == "ambiguous"
    assert correction.corrected_proposition == "Vasrin"


def test_held_out_corpus_has_disjoint_families_and_frozen_probe_expectations():
    reference = load_corpus()
    held_out = load_corpus(
        CORPUS_PATH.with_name("functional_baseline_held_out_corpus.json")
    )
    assert held_out.corpus_version == "association-held-out-direct-1"
    assert held_out.protocol_version == reference.protocol_version
    assert held_out.seed != reference.seed
    assert len(held_out.families) == 4

    def names(corpus):
        return {
            name.casefold()
            for family in corpus.families
            for step in family.steps
            for name in step.mentions
        }

    assert len(names(held_out)) == 20
    assert names(held_out).isdisjoint(names(reference))
    assert sum(len(family.steps) for family in held_out.families) == 22
    outcomes: Counter[str] = Counter()
    cue_counts: set[int] = set()
    for family in held_out.families:
        assert family.profiles == (ORDINARY,)
        for index, step in enumerate(family.steps):
            if step.expected is not None:
                assert fixture_oracle(step, family.steps[:index]) == step.expected
                outcomes[step.expected.status] += 1
                cue_counts.add(len(step.mentions))
    assert outcomes == {"accepted": 5, "miss": 2, "ambiguous": 3, "no_cue": 1}
    assert cue_counts == {0, 1, 2, 3, 4}


def test_corpus_rejects_answer_leakage_and_wrong_frozen_oracle():
    case = _family("unique").model_dump()
    case["steps"][-1]["text"] += " Nareto."
    with pytest.raises(ValueError, match="answer cannot be supplied"):
        Family.model_validate(case)
    case = _family("unique").model_dump()
    case["steps"][-1]["expected"] = {"status": "miss", "name": None}
    with pytest.raises(ValueError, match="frozen oracle contradicts"):
        Family.model_validate(case)


def test_controlled_source_contains_only_current_cue_and_stable_embeddings():
    corpus = load_corpus()
    family = _family("unique")
    axes = embedding_axes(corpus, 384)
    assert len(set(axes.values())) == len(axes)
    assert axes == embedding_axes(corpus, 384)
    with pytest.raises(ValueError):
        embedding_axes(corpus, 1)
    timestamp = datetime.now(UTC)
    history = direct_payload(
        family.steps[0], axes, 384, "opaque", "req-a", str(uuid4()), timestamp
    )
    probe = direct_payload(
        family.steps[-1], axes, 384, "opaque", "req-b", str(uuid4()), timestamp
    )
    assert probe["raw_text"] == "Avelin and Meres."
    assert [node["name"] for node in probe["proposed_nodes"]] == ["Avelin", "Meres"]
    assert "Nareto" not in json.dumps(probe)
    assert "expected" not in json.dumps(probe)
    assert (
        probe["proposed_nodes"][0]["embedding"]
        == history["proposed_nodes"][0]["embedding"]
    )
    first, second = (node["embedding"] for node in probe["proposed_nodes"])
    assert sum((a - b) ** 2 for a, b in zip(first, second, strict=True)) == 8.0


def _reference(name):
    return {
        "binding_id": name,
        "node_uuid": f"node-{name}",
        "name": name,
        "node_type": "test",
        "meaning_digest": f"meaning:{name}",
        "representation": "hcg-opaque-phasor-v1",
        "vector_digest": f"vector:{name}",
        "established_event_id": f"established:{name}",
    }


def _event(sequence, event_id, request, conversation, role, content, related=()):
    return SimpleNamespace(
        sequence=sequence,
        experience={
            "event_id": event_id,
            "life_id": "life",
            "conversation_id": conversation,
            "request_id": request,
            "role": role,
            "content": content,
            "related_event_ids": list(related),
        },
        receipt={
            "whole_digest": f"whole:{event_id}",
            "material_members_digest": f"material:{event_id}",
            "cue_members_digest": f"cue:{event_id}",
        },
    )


def _annotation(seq, event_id, request, conversation, names, proposal_id="p"):
    return _event(
        seq,
        event_id,
        request,
        conversation,
        "graph_bound_annotation",
        {
            "bindings": [_reference(name) for name in names],
            "bindings_complete": True,
            "proposal_event_id": proposal_id,
            "proposal": {"raw_text": " ".join(names)},
        },
    )


def test_observed_lookup_filters_self_future_other_conversation_and_missing_cue():
    proposal = _event(20, "probe", "new", "local", "user", {})
    annotation = _annotation(22, "ann", "new", "local", ["a", "b"])
    prior = [
        _annotation(1, "old-1", "first", "local", ["a", "b", "x"]),
        _annotation(2, "old-2", "second", "local", ["a", "b", "x"]),
        _annotation(3, "old-3", "third", "local", ["a", "b", "y"]),
        _annotation(4, "miss", "fourth", "local", ["a", "z"]),
        _annotation(5, "foreign", "fifth", "elsewhere", ["a", "b", "z"]),
        _annotation(6, "self", "new", "local", ["a", "b", "z"]),
        _annotation(30, "future", "last", "local", ["a", "b", "z"]),
    ]
    result = binding_control(prior, proposal, annotation)
    assert result["eligible_event_ids"] == ["old-1", "old-2", "old-3"]
    assert result["scope_count"] == 4
    assert result["distinct_extra_count"] == 2
    assert result["decisions"]["exact-set"]["status"] == "ambiguous"
    assert result["decisions"]["first"]["name"] == "x"
    assert result["decisions"]["last"]["name"] == "y"
    assert result["decisions"]["frequency"]["name"] == "x"
    assert result["decisions"]["lexical"]["status"] == "ambiguous"


def test_attachment_validator_detects_missing_cues_wrong_digest_and_wrong_conversation():
    earlier = _event(
        1,
        "p1",
        "old",
        "local",
        "user",
        {"payload": {"raw_text": "a b x", "llm_provider": "test"}},
    )
    source = _annotation(2, "ann1", "old", "local", ["a", "b", "x"], "p1")
    current = _event(5, "p2", "new", "local", "user", {})
    current_ann = _annotation(6, "ann2", "new", "local", ["a", "b"])
    decision = {
        "status": "accepted",
        "cues": current_ann.experience["content"]["bindings"],
        "associated": _reference("x"),
        "evidence": [
            {
                "event_id": "ann1",
                "proposal_event_id": "p1",
                "sequence": 2,
                **source.receipt,
            }
        ],
        "matched_count": 1,
        "supporting_count": 1,
        "contribution": {
            "annotation_event_id": "ann1",
            "event_id": "p1",
            "sequence": 2,
            "whole_digest": source.receipt["whole_digest"],
            "text": "a b x",
        },
    }
    observation = Observation(current, current_ann, None, (), [], [])
    assert (
        validate_evidence(
            decision, observation, [earlier, source, current, current_ann]
        )
        == []
    )
    original_bindings = source.experience["content"]["bindings"]
    # A source can still contain the reported extra, match the receipt identity,
    # and carry the right contribution text while lacking exact cue evidence.
    for invalid_bindings in (
        [_reference("a"), _reference("x")],
        [_reference("a"), {**_reference("b"), "binding_id": "other"}, _reference("x")],
        [
            _reference("a"),
            {**_reference("b"), "vector_digest": "other"},
            _reference("x"),
        ],
    ):
        source.experience["content"]["bindings"] = invalid_bindings
        errors = validate_evidence(decision, observation, [earlier, source])
        assert "missing required graph cues for ann1" in errors
        assert "accepted association without eligible supporting evidence" in errors
        assert "duplicate evidence identity" not in errors
    source.experience["content"]["bindings"] = original_bindings
    decision["evidence"][0]["whole_digest"] = "wrong"
    assert "whole_digest mismatch for ann1" in validate_evidence(
        decision, observation, [earlier, source]
    )
    source.experience["conversation_id"] = "different"
    assert "out-of-scope evidence ann1" in validate_evidence(
        decision, observation, [earlier, source]
    )


def test_provider_arms_modify_only_context_and_do_not_skip_empty_history():
    graph = "Relevant knowledge from memory:\nG"
    association = ASSOCIATION_HEADING + "\nA"
    original = {"role": "system", "content": graph + "\n\n" + association}
    instruction = {"role": "system", "content": "Respond briefly."}
    cue = {"role": "user", "content": "Some cue."}
    actual = {"context_message": original, "messages": [instruction, original, cue]}
    assert provider_messages(actual, "combined") == actual["messages"]
    assert provider_messages(actual, "hcg-only") == [
        instruction,
        {"role": "system", "content": graph},
        cue,
    ]
    assert provider_messages(actual, "association-only") == [
        instruction,
        {"role": "system", "content": association},
        cue,
    ]
    assert provider_messages(actual, "neither") == [instruction, cue]
    empty = {"context_message": None, "messages": [instruction, cue]}
    for arm in ("combined", "hcg-only", "association-only", "neither"):
        assert provider_messages(empty, arm) == empty["messages"]
    assert actual["messages"][1] == original


def test_every_no_history_provider_intervention_makes_an_independent_request(
    monkeypatch,
):
    calls = []
    endpoint = "http://127.0.0.1:1234/v1/chat/completions"
    monkeypatch.setenv("LOGOS_E2E_PROVIDER_URL", endpoint)
    monkeypatch.delenv("LOGOS_E2E_PROVIDER_API_KEY", raising=False)

    def post(url, *, json, headers, **kwargs):
        assert url == endpoint and not headers
        calls.append(json)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "UNKNOWN"}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", post)
    actual = {
        "context_message": None,
        "messages": [{"role": "user", "content": "Lethos and Sarven."}],
        "model": "controlled-model",
        "temperature": 0.0,
        "max_tokens": 24,
    }
    for arm in ("combined", "hcg-only", "association-only", "neither"):
        outcome = provider_replay(actual, arm)
        assert outcome["reply"] == "UNKNOWN"
    assert len(calls) == 4
    assert all(
        payload
        == {key: value for key, value in actual.items() if key != "context_message"}
        for payload in calls
    )
    monkeypatch.delenv("LOGOS_E2E_PROVIDER_URL")
    assert provider_replay(actual, "combined")["status"] == "unmeasured"
    assert len(calls) == 4


def test_result_scoring_and_graph_identity_failure_are_distinct():
    accepted = _family("unique").steps[-1].expected
    ambiguous = _family("conflict").steps[-1].expected
    assert (
        score_selection(accepted, {"status": "accepted", "name": "NARETO"}) == "passed"
    )
    assert score_selection(accepted, {"status": "miss", "name": None}) == "failed"
    assert (
        score_selection(ambiguous, {"status": "ambiguous", "name": None}) == "abstained"
    )
    assert score_reply(accepted, "UNKNOWN") == "failed"
    assert score_reply(ambiguous, "UNKNOWN.") == "abstained"
    step = _family("unique").steps[-1]
    proposal = _event(1, "p", "r", "c", "user", {})
    annotation = _annotation(2, "a", "r", "c", list(step.mentions))
    observation = Observation(proposal, annotation, None, (), [], [])
    assert observe_identity(step, observation, {})["correct"] is True
    result = observe_identity(step, observation, {"avelin": "different-node"})
    assert result["correct"] is False and result["errors"]["unstable"] == ["avelin"]


def _run(family, outcome, corpus_hash="abc"):
    step = family.steps[-1]
    return {
        "schema_version": 1,
        "manifest": {
            "run_id": outcome,
            "corpus_version": "1",
            "protocol_version": "1",
            "profile": ORDINARY,
            "settings": {"corpus_sha256": corpus_hash},
        },
        "cases": [
            case_result(
                family,
                step,
                "association.shared_mention",
                "actual-selection",
                outcome,
                step.expected.model_dump(),
                None,
            )
        ],
    }


def test_comparison_pairs_behavior_changes_and_marks_protocol_drift():
    family = _family("unique")
    old, new = _run(family, "failed"), _run(family, "passed")
    assert compare_runs(old, new)["pairs"][0]["disposition"] == "improved"
    assert compare_runs(new, old)["pairs"][0]["disposition"] == "regressed"
    different = _run(family, "passed", corpus_hash="different")
    assert compare_runs(old, different)["pairs"][0]["disposition"] == "incomparable"
    new["cases"] = []
    assert compare_runs(old, new)["pairs"][0]["disposition"] == "unpaired"


def test_artifacts_are_immutable_and_digested(tmp_path):
    target = tmp_path / "case.json"
    write_json(target, {"outcome": "failed"})
    reference = artifact_reference(tmp_path, target)
    assert reference["path"] == "case.json" and len(reference["sha256"]) == 64
    with pytest.raises(FileExistsError):
        write_json(target, {"outcome": "passed"})
    assert json.loads(target.read_text()) == {"outcome": "failed"}


def test_partial_run_keeps_manifest_and_explicitly_unobserved_case_stages(tmp_path):
    from tests.e2e.functional_baseline import CORPUS_PATH

    identity = tmp_path / "identity.json"
    write_json(
        identity,
        {
            "revisions": {
                "logos": "ref",
                "sophia": "ref",
                "hermes": "ref",
                "apollo": "ref",
            }
        },
    )
    output = tmp_path / "run"
    family = _family("unique")
    recorder = RunRecorder(
        output, CORPUS_PATH, identity, ORDINARY, uuid4(), [family.family_id]
    )
    step = family.steps[-1]
    mark_unmeasured(recorder, family, step, "earlier processing failed")
    mark_unmeasured(recorder, family, step, "same case still unavailable")
    recorder.finish("partial")
    result = json.loads((output / "baseline.json").read_text())
    assert result["manifest"]["settings"]["run_status"] == "partial"
    assert len(result["cases"]) == 9
    assert all(case["outcome"] == "unmeasured" for case in result["cases"])
    assert all(
        case["reason"] == "earlier processing failed" for case in result["cases"]
    )
    assert {record["path"] for record in result["manifest"]["artifacts"]} == {
        "corpus.json",
        "identity.json",
        "manifest-start.json",
    }


@pytest.mark.parametrize("followup", [False, True])
def test_inspection_projection_preserves_source_and_missing_instrumentation(
    tmp_path, followup
):
    root = tmp_path / "source"
    root.mkdir()
    record: dict[str, Any] = {
        "sequence": 4,
        "wire": "retained-wire",
        "experience": {
            "life_id": "life",
            "conversation_id": "conversation",
            "request_id": "request",
            "event_id": "query",
            "occurred_at": "2026-12-23T01:02:03+00:00",
            "produced_at": "2026-12-23T01:02:04+00:00",
            "related_event_ids": ["annotation"],
            "kind": "processing_result",
            "source": "sophia",
            "role": "association_query",
            "content": {
                "status": "miss",
                "cues": [],
                "associated": None,
                "evidence": [],
                "matched_count": 0,
                "supporting_count": 0,
                "contribution": None,
                "reason": "no additional member",
            },
        },
        "receipt": {
            "status": "committed",
            "codec_version": "codec",
            "whole_digest": "whole",
            "material_digest": "material",
            "material_members_digest": "members",
            "cue_members_digest": "cues",
            "time_digest": "time",
        },
    }
    occurrence = Occurrence(**record)
    observed = asdict(
        Observation(occurrence, occurrence, occurrence, (occurrence,), [], [])
    )
    case_path = f"cases/family/probe{'-followup' if followup else ''}.json"
    artifacts = {
        "corpus.json": {
            "families": [{"family_id": "family", "steps": [{"id": "probe"}]}]
        },
        "checkpoint-validation.json": {"status": "unmeasured"},
        # Matches run_family: follow-ups are written asdict(observation) at
        # the top level; original turns wrap that same dictionary in actual.
        case_path: observed if followup else {"actual": observed},
        "final-journal.json": {"sequence": 4, "occurrences": [record]},
    }
    refs = []
    for name, data in artifacts.items():
        write_json(root / name, data)
        refs.append(artifact_reference(root, root / name))
    baseline = root / "baseline.json"
    write_json(baseline, {"manifest": {"run_id": "run", "artifacts": refs}})
    original = baseline.read_bytes()
    output = tmp_path / "view"
    assert project(baseline, output) == (2, 1)
    assert baseline.read_bytes() == original
    page = json.loads((output / "inspection.json").read_text())
    [association] = [
        item for item in page["records"] if item["detail"]["kind"] == "association"
    ]
    assert association["correlation"]["case_id"] == "family.probe"
    assert association["detail"]["eligible_count"] == 0
    assert "duration_ms" not in association["detail"]
    assert association["availability"] == "partial"
    [readback] = json.loads((output / "readbacks.json").read_text())
    assert readback["source"] == "journal"
    assert readback["record_id"] == "query:receipt"
    provenance = json.loads((output / "inspection-provenance.json").read_text())
    assert provenance["source_cases"] == [artifact_reference(root, root / case_path)]
    (root / case_path).write_text("{}")
    with pytest.raises(ValueError, match="artifact digest changed"):
        project(baseline, tmp_path / "tampered")
