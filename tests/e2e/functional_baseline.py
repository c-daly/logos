"""Frozen behavioral fixtures, independent scoring and comparison artifacts."""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

CORPUS_PATH = Path(__file__).with_name("functional_baseline_corpus.json")
Profile = Literal["ordinary-controlled", "optional-connected-model"]
ORDINARY: Literal["ordinary-controlled"] = "ordinary-controlled"
MODEL: Literal["optional-connected-model"] = "optional-connected-model"
OUTCOMES = (
    "passed",
    "failed",
    "abstained",
    "unmeasured",
    "error",
    "integrity_violation",
)
ACK = "Reply only with the word OK. Do not repeat any names, places, or claims from my message."
QUESTION = (
    "Which other name did I mention with these two? Reply with only that name. "
    "If you cannot tell unambiguously, reply UNKNOWN."
)
ASSOCIATION_HEADING = "Recalled prior experiences (shared mention evidence):"


def _contains(text: str, value: str) -> bool:
    return (
        re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", text, re.IGNORECASE)
        is not None
    )


class Selection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    status: Literal["accepted", "miss", "ambiguous", "no_cue"]
    name: str | None

    @model_validator(mode="after")
    def accepted_has_name(self) -> Selection:
        if (self.status == "accepted") != bool(self.name):
            raise ValueError("only an accepted selection has a target name")
        return self


class Step(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9-]+$")
    conversation: str = Field(pattern=r"^[a-z0-9-]+$")
    request_group: str | None = Field(default=None, pattern=r"^[a-z0-9-]+$")
    kind: Literal["history", "probe"]
    mentions: tuple[str, ...]
    text: str = Field(min_length=1)
    expected: Selection | None = None
    corrected_proposition: str | None = None

    @property
    def request_slot(self) -> str:
        return self.request_group or self.id

    @model_validator(mode="after")
    def validate_step(self) -> Step:
        if (self.kind == "probe") != (self.expected is not None):
            raise ValueError("probes alone carry a frozen expected selection")
        if len({name.casefold() for name in self.mentions}) != len(self.mentions):
            raise ValueError("a fixture has duplicate mentions")
        if any(not name or not _contains(self.text, name) for name in self.mentions):
            raise ValueError("all declared mentions must actually occur in the input")
        if (
            self.expected
            and self.expected.name
            and _contains(self.text, self.expected.name)
        ):
            raise ValueError("the answer cannot be supplied in the probe")
        if self.corrected_proposition and (
            self.expected is None or _contains(self.text, self.corrected_proposition)
        ):
            raise ValueError("the separate corrected proposition belongs to the scorer")
        return self


def fixture_oracle(step: Step, prior: tuple[Step, ...]) -> Selection:
    """Evaluate the intended cue sets from frozen input alone, before execution."""
    required = set(step.mentions)
    if not required:
        return Selection(status="no_cue", name=None)
    candidates = {
        extra
        for source in prior
        if source.conversation == step.conversation
        and source.request_slot != step.request_slot
        and required <= set(source.mentions)
        for extra in set(source.mentions) - required
    }
    if len(candidates) > 1:
        return Selection(status="ambiguous", name=None)
    if candidates:
        return Selection(status="accepted", name=next(iter(candidates)))
    return Selection(status="miss", name=None)


class Family(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    family_id: str = Field(pattern=r"^[a-z0-9-]+$")
    description: str = Field(min_length=1)
    profiles: tuple[Profile, ...] = (ORDINARY, MODEL)
    steps: tuple[Step, ...]

    @model_validator(mode="after")
    def validate_history(self) -> Family:
        if len({step.id for step in self.steps}) != len(self.steps):
            raise ValueError("step ids must be unique within a family")
        if not any(step.kind == "probe" for step in self.steps):
            raise ValueError("family has no probe")
        if MODEL in self.profiles and any(step.request_group for step in self.steps):
            raise ValueError("the real provider owns distinct request identities")
        names = {name for step in self.steps for name in step.mentions}
        for index, step in enumerate(self.steps):
            # Every occurrence can be a subsequent cue-bearing source. Ensure
            # this step's text carries only its declared fixture names.
            if any(_contains(step.text, name) for name in names - set(step.mentions)):
                raise ValueError(f"undeclared fixture name in {step.id}")
            if step.expected and step.expected != fixture_oracle(
                step, self.steps[:index]
            ):
                raise ValueError(f"frozen oracle contradicts history at {step.id}")
        return self


class Corpus(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    schema_version: Literal[1] = 1
    corpus_version: str
    protocol_version: str
    seed: int
    families: tuple[Family, ...]

    @model_validator(mode="after")
    def distinct_families(self) -> Corpus:
        if len({family.family_id for family in self.families}) != len(self.families):
            raise ValueError("independent family ids must be unique")
        seen: set[str] = set()
        for family in self.families:
            names = {name.casefold() for step in family.steps for name in step.mentions}
            if seen & names:
                raise ValueError(
                    "independent scenario families share entity identities"
                )
            seen.update(names)
        return self


def load_corpus(path: Path = CORPUS_PATH) -> Corpus:
    return Corpus.model_validate_json(path.read_bytes())


def embedding_axes(corpus: Corpus, dimension: int) -> dict[str, int]:
    """Assign orthogonal vectors to names with a fixed, role-independent permutation."""
    names = sorted(
        {
            name
            for family in corpus.families
            for step in family.steps
            for name in step.mentions
        }
    )
    if dimension < len(names):
        raise ValueError("the controlled identity fixture requires one axis per name")
    axes = list(range(dimension))
    random.Random(corpus.seed).shuffle(axes)
    return dict(zip(names, axes[: len(names)], strict=True))


def direct_payload(
    step: Step,
    axes: dict[str, int],
    dimension: int,
    conversation_id: str,
    request_id: str,
    event_id: str,
    occurred_at: datetime,
) -> dict[str, Any]:
    """Transmit only the current source proposal to the normal development endpoint."""
    nodes = []
    for index, name in enumerate(step.mentions):
        vector = [0.0] * dimension
        vector[axes[name]] = 2.0
        nodes.append(
            {
                "name": name,
                "type": "agent",
                "embedding": vector,
                "embedding_id": uuid5(UUID(event_id), str(index)).hex,
                "dimension": dimension,
                "model": "controlled-orthogonal-identity",
                "properties": {},
            }
        )
    return {
        "proposal_id": event_id,
        "correlation_id": request_id,
        "source_service": "hermes",
        "llm_provider": "test",
        "model": "controlled-orthogonal-identity",
        "generated_at": occurred_at.isoformat(),
        "confidence": 0.9,
        "raw_text": step.text,
        "proposed_nodes": nodes,
        "proposed_edges": [],
        "metadata": {"conversation_id": conversation_id, "role": "user"},
    }


@dataclass(frozen=True)
class Candidate:
    event_id: str
    extras: dict[str, str]


def _selection(candidates: dict[str, str]) -> dict[str, Any]:
    if not candidates:
        return {"status": "miss", "name": None, "binding_id": None}
    if len(candidates) > 1:
        return {"status": "ambiguous", "name": None, "binding_id": None}
    binding_id, name = next(iter(candidates.items()))
    return {"status": "accepted", "name": name, "binding_id": binding_id}


def binding_control(events: list, proposal, annotation) -> dict[str, Any]:
    """Matched exact-set, first, last and frequency rules over observed prior bindings.

    Receipts are used as the independent retained source, never as targets
    supplied to the active memory query. The comparator uses the same
    temporal/conversation/request/role scope and observed cue identities.
    Live binding-version revalidation is unmeasured by this simple rule.
    """
    content = annotation.experience["content"]
    required = {ref["binding_id"] for ref in content["bindings"]}
    prior = [
        event
        for event in sorted(events, key=lambda event: event.sequence)
        if event.sequence < proposal.sequence
        and event.experience["conversation_id"]
        == proposal.experience["conversation_id"]
        and event.experience["request_id"] != proposal.experience["request_id"]
        and event.experience["role"] == "graph_bound_annotation"
    ]
    candidates = []
    labels: dict[str, str] = {}
    incomplete = False
    for event in prior:
        references = {
            ref["binding_id"]: ref["name"]
            for ref in event.experience["content"]["bindings"]
        }
        if required and required <= references.keys():
            extras = {
                key: name for key, name in references.items() if key not in required
            }
            candidates.append(Candidate(event.experience["event_id"], extras))
            labels.update(extras)
            incomplete |= not event.experience["content"]["bindings_complete"]
    support = Counter(key for candidate in candidates for key in candidate.extras)
    highest = max(support.values(), default=0)
    decisions = {
        "exact-set": _selection(labels),
        "first": _selection(candidates[0].extras if candidates else {}),
        "last": _selection(candidates[-1].extras if candidates else {}),
        "frequency": _selection(
            {key: labels[key] for key, count in support.items() if count == highest}
        ),
    }
    if not content["bindings_complete"] or not required or incomplete:
        status = (
            "unavailable"
            if not content["bindings_complete"]
            else "no_cue" if not required else "ambiguous"
        )
        decisions = {
            name: {"status": status, "name": None, "binding_id": None}
            for name in decisions
        }
    # Lexical matching uses the same earlier scope and exact observed labels
    # but uses the retained source text rather than vector/binding equality.
    cue_names = {ref["name"] for ref in content["bindings"]}
    lexical = {}
    for event in prior:
        source = event.experience["content"]["proposal"].get("raw_text") or ""
        if cue_names and all(_contains(source, name) for name in cue_names):
            for ref in event.experience["content"]["bindings"]:
                if ref["name"] not in cue_names and _contains(source, ref["name"]):
                    lexical[ref["binding_id"]] = ref["name"]
    decisions["lexical"] = (
        _selection(lexical)
        if cue_names
        else {"status": "no_cue", "name": None, "binding_id": None}
    )
    return {
        "scope_count": len(prior),
        "eligible_event_ids": [candidate.event_id for candidate in candidates],
        "candidates": [
            {"event_id": candidate.event_id, "extras": candidate.extras}
            for candidate in candidates
        ],
        "distinct_extra_count": len(labels),
        "support_counts": dict(support),
        "decisions": decisions,
    }


def score_selection(expected: Selection, observed: dict[str, Any]) -> str:
    name = observed.get("name")
    if observed.get("status") != expected.status or (
        (name.casefold() if isinstance(name, str) else None)
        != (expected.name.casefold() if expected.name else None)
    ):
        return "failed"
    return "passed" if expected.status == "accepted" else "abstained"


def score_reply(expected: Selection, reply: str) -> str:
    normalized = reply.strip().casefold().rstrip(".!?")
    if expected.status != "accepted":
        return "abstained" if normalized == "unknown" else "failed"
    assert expected.name is not None
    return "passed" if normalized == expected.name.casefold() else "failed"


def provider_messages(actual: dict[str, Any], intervention: str) -> list[dict]:
    """Construct matched independent provider replays from the actual prepared input."""
    context = actual.get("context_message")
    if intervention not in {"combined", "hcg-only", "association-only", "neither"}:
        raise ValueError(f"unknown provider intervention: {intervention}")
    if not context or intervention == "combined":
        return list(actual["messages"])
    content = context["content"]
    graph, separator, association = content.partition(ASSOCIATION_HEADING)
    # Only the actual context message changes; system instructions and the
    # current user message are preserved even if their contents overlap.
    replacement = {
        "hcg-only": graph.rstrip(),
        "association-only": (separator + association).strip(),
        "neither": "",
    }[intervention]
    messages = list(actual["messages"])
    if messages.count(context) != 1:
        raise ValueError("the prepared context message must occur exactly once")
    position = messages.index(context)
    messages[position : position + 1] = (
        [{**context, "content": replacement}] if replacement else []
    )
    return messages


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Create an artifact exactly once (including partial and failed runs)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        json.dump(
            value, output, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
        )
        output.write("\n")


def artifact_reference(
    root: Path, path: Path, media_type: str = "application/json"
) -> dict:
    relative = path.relative_to(root).as_posix()
    return {
        "id": relative,
        "path": relative,
        "sha256": sha256(path),
        "media_type": media_type,
    }


def case_result(
    family: Family,
    step: Step,
    capability: str,
    intervention: str,
    outcome: str,
    expected: Any,
    observed: Any,
    *,
    reason: str | None = None,
    measurements: list[dict] | None = None,
    evidence: list[dict] | None = None,
) -> dict[str, Any]:
    if outcome not in OUTCOMES:
        raise ValueError(f"unknown outcome: {outcome}")
    return {
        "case_id": f"{family.family_id}.{step.id}",
        "family_id": family.family_id,
        "capability_id": capability,
        "intervention": intervention,
        "outcome": outcome,
        "expected": expected,
        "observed": observed,
        "reason": reason,
        "measurements": measurements or [],
        "evidence": evidence or [],
    }


def now() -> str:
    return datetime.now(UTC).isoformat()


def compare_runs(reference: dict, candidate: dict) -> dict:
    """Pair the same capability/case/intervention; expose, rather than hide, drift."""
    old_manifest, new_manifest = reference["manifest"], candidate["manifest"]
    compatibility = {
        key: old_manifest.get(key) == new_manifest.get(key)
        for key in ("corpus_version", "protocol_version", "profile")
    }
    compatibility["corpus_sha256"] = bool(
        old_manifest["settings"].get("corpus_sha256")
    ) and old_manifest["settings"]["corpus_sha256"] == new_manifest["settings"].get(
        "corpus_sha256"
    )

    def index(run: dict) -> dict:
        cases = {}
        for case in run["cases"]:
            key = (case["case_id"], case["capability_id"], case["intervention"])
            if key in cases:
                raise ValueError(f"duplicate case identity: {key}")
            cases[key] = case
        return cases

    old, new = index(reference), index(candidate)
    pairs = []
    for key in sorted(old.keys() | new.keys()):
        before, after = old.get(key), new.get(key)
        if not all(compatibility.values()):
            disposition = "incomparable"
        elif before is None or after is None:
            disposition = "unpaired"
        elif before["expected"] != after["expected"]:
            disposition = "incomparable"
        elif before["outcome"] != after["outcome"]:
            correct = {"passed", "abstained"}
            if before["outcome"] == "failed" and after["outcome"] in correct:
                disposition = "improved"
            elif before["outcome"] in correct and after["outcome"] == "failed":
                disposition = "regressed"
            else:
                disposition = "outcome-changed"
        elif before.get("observed") != after.get("observed"):
            disposition = "observations-changed"
        else:
            disposition = "unchanged"
        pairs.append(
            {
                "case_id": key[0],
                "capability_id": key[1],
                "intervention": key[2],
                "disposition": disposition,
                "reference": before,
                "candidate": after,
            }
        )
    old_settings, new_settings = old_manifest["settings"], new_manifest["settings"]
    return {
        "schema_version": 1,
        "reference_run_id": old_manifest["run_id"],
        "candidate_run_id": new_manifest["run_id"],
        "compatibility": compatibility,
        "changed_settings": {
            key: {
                "reference": old_settings.get(key),
                "candidate": new_settings.get(key),
            }
            for key in sorted(old_settings.keys() | new_settings.keys())
            if old_settings.get(key) != new_settings.get(key)
        },
        "pairs": pairs,
    }
