"""Request identity, canonical wire representation and semantic boundaries."""

import hashlib
import json
from datetime import UTC, datetime, timedelta, timezone
from importlib import import_module
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest
import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from logos_events import language
from logos_events.language import (
    AbstainAct,
    CommunicativeIntent,
    DirectedClaim,
    EntityTerm,
    FollowupCommunication,
    GraphEvidence,
    InformAct,
    LanguageDecision,
    LanguageRealization,
    LanguageRealizationRequest,
    LiteralTerm,
    OccurrenceEvidence,
    RelationIntent,
    SharedMentionIntent,
    assistant_output_id,
    decision_key,
    first_decision_id,
    followup_action_id,
    user_generation,
    user_observation_id,
    user_proposal_id,
)
from scripts.render_language_realization_schema import language_components

OBSERVED = datetime(2026, 12, 23, 4, 5, 6, 123456, tzinfo=UTC)
CONVERSATION = "café"
REQUEST = "request"
LIFE = "life"


def _decision() -> LanguageDecision:
    generation = user_generation(CONVERSATION, REQUEST, OBSERVED)
    return LanguageDecision(
        decision_id=first_decision_id(LIFE, CONVERSATION, REQUEST, generation),
        life_id=LIFE,
        conversation_id=CONVERSATION,
        request_id=REQUEST,
        user_event_id=user_observation_id(CONVERSATION, REQUEST),
        user_generation=generation,
        based_on_sequence=5,
        decided_at=OBSERVED + timedelta(seconds=1),
        evidence=(
            OccurrenceEvidence(
                ref="e1",
                life_id=LIFE,
                event_id="previous",
                sequence=3,
                whole_digest="a" * 64,
                material_members_digest="b" * 64,
            ),
            GraphEvidence(
                ref="e2",
                record_id="edge-1",
                record_kind="edge",
                snapshot_digest="c" * 64,
            ),
        ),
        act=InformAct(
            claims=(
                DirectedClaim(
                    claim_id="claim",
                    subject=EntityTerm(ref="node-1", label="A"),
                    predicate=EntityTerm(ref="relation-1", label="has mass"),
                    object=LiteralTerm(value=1.5, unit="kg"),
                    certainty="possible",
                    polarity="negative",
                    scope="record",
                    attribution="earlier measurement",
                    valid_from=OBSERVED - timedelta(days=1),
                    valid_until=OBSERVED,
                    support_refs=("e1", "e2"),
                ),
            )
        ),
    )


def test_hermes_compatible_turn_identity():
    token = hashlib.sha256(
        json.dumps(
            [CONVERSATION, REQUEST], ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
    expected_event = str(uuid5(NAMESPACE_URL, f"hermes:{token}:user-observation"))
    expected_proposal = str(uuid5(NAMESPACE_URL, f"hermes:{token}:user-proposal"))
    expected_output = str(uuid5(NAMESPACE_URL, f"hermes:{token}:assistant-output"))
    expected_generation = f"00001797998706123456:{token}:00"
    epoch_micros = int(OBSERVED.timestamp() * 1_000_000)
    assert expected_generation == f"{epoch_micros:020d}:{token}:00"
    assert user_observation_id(CONVERSATION, REQUEST) == expected_event
    assert user_proposal_id(CONVERSATION, REQUEST) == expected_proposal
    assert assistant_output_id(CONVERSATION, REQUEST) == expected_output
    assert user_generation(CONVERSATION, REQUEST, OBSERVED) == expected_generation
    assert (
        user_generation(
            CONVERSATION, REQUEST, OBSERVED.astimezone(timezone(timedelta(hours=-5)))
        )
        == expected_generation
    )
    with pytest.raises(ValueError):
        user_generation(CONVERSATION, REQUEST, OBSERVED.replace(tzinfo=None))


def test_canonical_roundtrip_and_semantic_identity():
    plan = _decision()
    raw = plan.canonical_json()
    assert LanguageDecision.model_validate_json(raw) == plan
    assert "café" in raw
    assert plan.digest() == hashlib.sha256(raw.encode()).hexdigest()
    assert (
        plan.digest()
        == LanguageDecision.model_validate_json(
            json.dumps(json.loads(raw), indent=2)
        ).digest()
    )
    new_key = decision_key("other-life", CONVERSATION, REQUEST, plan.user_generation)
    assert new_key != decision_key(LIFE, CONVERSATION, REQUEST, plan.user_generation)
    changed_generation = user_generation(
        CONVERSATION, REQUEST, OBSERVED + timedelta(microseconds=1)
    )
    assert (
        first_decision_id(LIFE, CONVERSATION, REQUEST, changed_generation)
        != plan.decision_id
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", 2),
        ("version", True),
        ("version", 1.0),
        ("request_id", "other-request"),
        ("conversation_id", "other-conversation"),
        ("life_id", "other-life"),
        ("user_event_id", "wrong-event"),
        ("decision_id", "other-decision"),
        ("based_on_sequence", 2),
        ("decided_at", "2026-12-22T00:00:00Z"),
        ("supersedes", "wrong-predecessor"),
    ],
)
def test_invalid_decision_cannot_be_admitted(field, value):
    payload = json.loads(_decision().canonical_json())
    payload[field] = value
    with pytest.raises(ValidationError):
        LanguageDecision.model_validate_json(json.dumps(payload))


def test_rejects_unresolved_references_and_later_occurrences():
    payload = json.loads(_decision().canonical_json())
    payload["act"]["claims"][0]["support_refs"] = ["absent"]
    with pytest.raises(ValidationError):
        LanguageDecision.model_validate_json(json.dumps(payload))
    payload = json.loads(_decision().canonical_json())
    payload["evidence"][0]["sequence"] = 6
    with pytest.raises(ValidationError):
        LanguageDecision.model_validate_json(json.dumps(payload))
    payload = json.loads(_decision().canonical_json())
    payload["evidence"].append(payload["evidence"][0])
    with pytest.raises(ValidationError):
        LanguageDecision.model_validate_json(json.dumps(payload))


def test_scoped_claim_requires_attribution_and_valid_interval():
    payload = json.loads(_decision().canonical_json())
    payload["act"]["claims"][0]["attribution"] = None
    with pytest.raises(ValidationError):
        LanguageDecision.model_validate_json(json.dumps(payload))
    payload = json.loads(_decision().canonical_json())
    payload["act"]["claims"][0]["valid_from"] = "2027-01-01T00:00:00Z"
    with pytest.raises(ValidationError):
        LanguageDecision.model_validate_json(json.dumps(payload))


def test_explicit_abstention_and_revision_remain_distinct():
    payload = json.loads(_decision().canonical_json())
    payload["act"] = AbstainAct(reason="conflicting_evidence").model_dump(mode="json")
    payload["supersedes"] = payload["decision_id"]
    payload["decision_id"] = "new-identified-revision"
    revision = LanguageDecision.model_validate_json(json.dumps(payload))
    assert revision.act.kind == "abstain"
    assert revision.supersedes == _decision().decision_id
    assert revision.digest() != _decision().digest()


@pytest.mark.parametrize("value", [True, 1, 1.0, "1"])
def test_literal_types_survive_wire(value):
    original = LiteralTerm(value=value)
    restored = LiteralTerm.model_validate_json(original.model_dump_json())
    assert type(restored.value) is type(value)
    assert restored.value == value


def test_invalid_unit_and_nonfinite_values():
    with pytest.raises(ValidationError):
        LiteralTerm(value=True, unit="kg")
    with pytest.raises(ValidationError):
        LiteralTerm(value=float("nan"))


def test_decision_total_wire_size_is_bounded():
    payload = json.loads(_decision().canonical_json())
    template = payload["act"]["claims"][0]
    template["object"] = {"kind": "literal", "value": "x" * 4096}
    payload["act"]["claims"] = [
        dict(template, claim_id=f"claim-{i}") for i in range(16)
    ]
    with pytest.raises(ValidationError, match="byte limit"):
        LanguageDecision.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    "query",
    [
        RelationIntent(anchor_name="Meret", relation="SUPPLIES", direction="incoming"),
        SharedMentionIntent(cue_names=("Meret", "Luvan")),
    ],
)
def test_communicative_intent_only_contains_question(query):
    original = CommunicativeIntent(query=query)
    assert (
        CommunicativeIntent.model_validate_json(original.model_dump_json()) == original
    )
    payload = original.model_dump(mode="json")
    payload["query"]["answer"] = "injected target"
    with pytest.raises(ValidationError):
        CommunicativeIntent.model_validate_json(json.dumps(payload))


def test_intent_rejects_duplicate_cues_and_unknown_version():
    with pytest.raises(ValidationError):
        SharedMentionIntent(cue_names=("Name", "name"))
    with pytest.raises(ValidationError):
        CommunicativeIntent.model_validate_json(
            '{"version":true,"query":{"kind":"shared_mention","cue_names":["one"]}}'
        )


def _followup(*, foreground_sequence: int = 4) -> FollowupCommunication:
    decision = _decision()
    foreground = assistant_output_id(decision.conversation_id, decision.request_id)
    return FollowupCommunication(
        action_id=followup_action_id(
            decision.life_id, decision.decision_id, foreground
        ),
        decision=decision,
        decision_sequence=6,
        foreground_output_event_id=foreground,
        foreground_output_sequence=foreground_sequence,
        based_on_sequence=max(6, foreground_sequence),
        selected_at=OBSERVED + timedelta(seconds=2),
    )


@pytest.mark.parametrize("foreground_sequence", [4, 7])
def test_followup_identity_and_canonical_wire_accept_either_arrival_order(
    foreground_sequence,
):
    action = _followup(foreground_sequence=foreground_sequence)
    raw = action.canonical_json()
    assert FollowupCommunication.model_validate_json(raw) == action
    assert action.decision == _decision()
    assert action.digest() == hashlib.sha256(raw.encode()).hexdigest()
    assert "café" in raw
    assert (
        FollowupCommunication.model_validate_json(
            json.dumps(json.loads(raw), indent=2)
        ).digest()
        == action.digest()
    )
    assert action.action_id == followup_action_id(
        LIFE, action.decision.decision_id, assistant_output_id(CONVERSATION, REQUEST)
    )
    assert action.action_id != followup_action_id(
        "other-life", action.decision.decision_id, action.foreground_output_event_id
    )
    assert action.action_id != followup_action_id(
        LIFE, "other-decision", action.foreground_output_event_id
    )
    assert action.action_id != followup_action_id(
        LIFE, action.decision.decision_id, assistant_output_id(CONVERSATION, "other")
    )
    with pytest.raises(ValidationError):
        action.foreground_output_sequence = 10


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", 2),
        ("version", True),
        ("version", 1.0),
        ("action_id", "wrong-action"),
        ("foreground_output_event_id", assistant_output_id(CONVERSATION, "other")),
        ("foreground_output_event_id", assistant_output_id("other", REQUEST)),
        ("foreground_output_sequence", 0),
        ("foreground_output_sequence", 6),
        ("foreground_output_sequence", 7),
        ("decision_sequence", 5),
        ("decision_sequence", 7),
        ("decision_sequence", True),
        ("based_on_sequence", 5),
        ("selected_at", "2026-12-23T04:05:06Z"),
        ("selected_at", "2026-12-23T04:05:08"),
        ("acknowledged", True),
    ],
)
def test_followup_rejects_inconsistent_wire_material(field, value):
    payload = json.loads(_followup().canonical_json())
    payload[field] = value
    with pytest.raises(ValidationError):
        FollowupCommunication.model_validate_json(json.dumps(payload))


def test_followup_rejects_action_for_another_request_even_with_matching_action_id():
    payload = json.loads(_followup().canonical_json())
    output_id = assistant_output_id(CONVERSATION, "other-request")
    payload["foreground_output_event_id"] = output_id
    payload["action_id"] = followup_action_id(
        LIFE, payload["decision"]["decision_id"], output_id
    )
    with pytest.raises(ValidationError, match="foreground output"):
        FollowupCommunication.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    "act",
    [
        {"kind": "abstain", "reason": "conflicting_evidence"},
        {"kind": "defer", "reason": "more evidence needed"},
    ],
)
def test_followup_requires_informative_act(act):
    payload = json.loads(_followup().canonical_json())
    payload["decision"]["act"] = act
    decision = LanguageDecision.model_validate_json(json.dumps(payload["decision"]))
    assert decision.act.kind == act["kind"]
    with pytest.raises(ValidationError, match="initial informative decision"):
        FollowupCommunication.model_validate_json(json.dumps(payload))


def test_followup_rejects_revision_even_with_matching_action_id():
    payload = json.loads(_followup().canonical_json())
    decision = payload["decision"]
    decision["supersedes"] = decision["decision_id"]
    decision["decision_id"] = "new-identified-revision"
    LanguageDecision.model_validate_json(json.dumps(decision))
    payload["action_id"] = followup_action_id(
        LIFE, decision["decision_id"], payload["foreground_output_event_id"]
    )
    with pytest.raises(ValidationError, match="initial informative decision"):
        FollowupCommunication.model_validate_json(json.dumps(payload))


def test_followup_canonical_wire_size_is_bounded(monkeypatch):
    raw = _followup().canonical_json()
    monkeypatch.setattr(language, "MAX_FOLLOWUP_BYTES", len(raw.encode()) - 1)
    with pytest.raises(ValidationError, match="byte limit"):
        FollowupCommunication.model_validate_json(raw)


def test_language_realization_identifies_the_exact_selected_decision():
    decision = _decision()
    realization = LanguageRealization(
        decision_id=decision.decision_id,
        decision_digest=decision.digest(),
        renderer_version="deterministic-v1",
        text="The selected words.",
    )
    assert (
        LanguageRealization.model_validate_json(realization.model_dump_json())
        == realization
    )
    for field, value in (
        ("version", True),
        ("decision_digest", "not-a-digest"),
        ("renderer_version", ""),
        ("text", " \t"),
        ("text", "x" * (language.MAX_REALIZATION_TEXT_CHARS + 1)),
        ("action_id", "unexpected"),
    ):
        payload = realization.model_dump(mode="json")
        payload[field] = value
        with pytest.raises(ValidationError):
            LanguageRealization.model_validate_json(json.dumps(payload))


def test_realization_request_preserves_exact_wire_and_rejects_reserialization():
    decision = _decision()
    # The source contains Unicode, an aware timestamp with microseconds and
    # floating-point literals. Keep the inner JSON opaque in transport.
    request = LanguageRealizationRequest(decision_json=decision.canonical_json())
    restored = LanguageRealizationRequest.model_validate_json(request.model_dump_json())
    assert restored.decision_json == request.decision_json
    assert restored.selected_decision().digest() == decision.digest()
    with pytest.raises(ValidationError, match="exact canonical"):
        LanguageRealizationRequest(
            decision_json=json.dumps(json.loads(request.decision_json), indent=2)
        )
    with pytest.raises(ValidationError):
        LanguageRealizationRequest(decision_json="{}")
    with pytest.raises(ValidationError):
        LanguageRealizationRequest(
            decision_json="x" * (language.MAX_DECISION_BYTES + 1)
        )


def test_hermes_realization_openapi_matches_wire_models():
    root = Path(__file__).resolve().parents[2]
    spec = yaml.safe_load((root / "contracts/hermes.openapi.yaml").read_text())
    components = language_components()
    schemas = spec["components"]["schemas"]
    assert {name: schemas[name] for name in components} == components
    operation = spec["paths"]["/language/realize"]["post"]
    assert operation["security"] == [{"bearerAuth": []}]
    request_schema = operation["requestBody"]["content"]["application/json"]["schema"]
    response_schema = operation["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    assert request_schema == {"$ref": "#/components/schemas/LanguageRealizationRequest"}
    assert response_schema == {"$ref": "#/components/schemas/LanguageRealization"}
    decision = _decision()
    realization = LanguageRealization(
        decision_id=decision.decision_id,
        decision_digest=decision.digest(),
        renderer_version="deterministic-v1",
        text="Rendered words.",
    )
    request = LanguageRealizationRequest(decision_json=decision.canonical_json())
    for schema, model in ((request_schema, request), (response_schema, realization)):
        Draft202012Validator({**schema, "components": spec["components"]}).validate(
            model.model_dump(mode="json")
        )


def test_generated_python_realization_preserves_canonical_decision(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "sdk/python/hermes"))
    sdk = import_module("logos_hermes_sdk.models")
    decision = _decision()
    request = LanguageRealizationRequest(decision_json=decision.canonical_json())
    sdk_request = sdk.LanguageRealizationRequest.from_json(request.model_dump_json())
    assert sdk_request.decision_json == request.decision_json
    restored = LanguageRealizationRequest.model_validate_json(sdk_request.to_json())
    assert restored.selected_decision().digest() == decision.digest()
    result = LanguageRealization(
        decision_id=decision.decision_id,
        decision_digest=decision.digest(),
        renderer_version="deterministic-v1",
        text=' The selected "café" words.',
    )
    sdk_result = sdk.LanguageRealization.from_json(result.model_dump_json())
    assert LanguageRealization.model_validate_json(sdk_result.to_json()) == result
    with pytest.raises(ValidationError):
        sdk.LanguageRealization.from_dict({**sdk_result.to_dict(), "text": " \t"})
