"""Validate the replayable conversation message contract."""

from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from logos_events.language import (
    ConversationMessagePage,
    ConversationUtterance,
    followup_output_id,
)
from scripts.render_conversation_schema import (
    conversation_components,
    render_conversation_contract,
)

STAMP = datetime(2026, 12, 23, 19, 5, 9, 123456, tzinfo=UTC)
DIGEST = "a" * 64


def _utterance(**overrides):
    return ConversationUtterance(
        **{
            "event_id": "observed-user",
            "life_id": "life-a",
            "conversation_id": "conversation-a",
            "request_id": "request-a",
            "sequence": 2,
            "role": "user",
            "text": "Original words, café.",
            "occurred_at": STAMP,
            "kind": "foreground",
            **overrides,
        }
    )


def _followup(**overrides):
    return _utterance(
        **{
            "event_id": followup_output_id("action-a"),
            "sequence": 5,
            "role": "assistant",
            "kind": "followup",
            "action_id": "action-a",
            "decision_id": "decision-a",
            "decision_digest": DIGEST,
            "text": "Afterthought: café.",
            **overrides,
        }
    )


def _page(**overrides):
    return ConversationMessagePage(
        **{
            "life_id": "life-a",
            "conversation_id": "conversation-a",
            "through_sequence": 10,
            "next_sequence": 6,
            "has_more": True,
            "messages": (_utterance(), _followup()),
            **overrides,
        }
    )


def test_exact_provenance_and_content_roundtrip():
    user = _utterance(text=" ")
    assistant = _utterance(
        event_id="foreground-output",
        role="assistant",
        decision_id="consumed-decision",
        decision_digest=DIGEST,
    )
    followup = _followup()
    assert followup.event_id == "followup-output:action-a"
    for utterance in (user, assistant, followup):
        assert ConversationUtterance.model_validate_json(
            utterance.model_dump_json()
        ) == (utterance)
    page = _page()
    assert ConversationMessagePage.model_validate_json(page.model_dump_json()) == page


@pytest.mark.parametrize(
    "overrides",
    [
        {"event_id": ""},
        {"sequence": 0},
        {"occurred_at": STAMP.replace(tzinfo=None)},
        {"decision_id": "decision-a"},
        {"decision_digest": DIGEST},
        {"decision_id": "decision-a", "decision_digest": DIGEST},
        {"action_id": "action-a"},
    ],
)
def test_rejects_invalid_foreground_utterance(overrides):
    with pytest.raises(ValidationError):
        _utterance(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        {"action_id": None},
        {"decision_id": None, "decision_digest": None},
        {"role": "user"},
        {"event_id": "some-other-output"},
        {"decision_digest": "invalid"},
    ],
)
def test_rejects_invalid_followup_provenance(overrides):
    with pytest.raises(ValidationError):
        _followup(**overrides)


def test_cursor_can_advance_past_unprojected_occurrences():
    scanned = _page(messages=(), next_sequence=5)
    assert scanned.has_more and scanned.next_sequence == 5 and not scanned.messages
    complete = _page(messages=(), next_sequence=10, has_more=False)
    assert complete.next_sequence == complete.through_sequence
    genesis = _page(through_sequence=0, next_sequence=0, has_more=False, messages=())
    assert genesis.next_sequence == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"version": True},
        {"through_sequence": -1},
        {"next_sequence": -1},
        {"next_sequence": 11},
        {"next_sequence": 10, "has_more": True},
        {"has_more": False},
        {"next_sequence": 4},
        {"messages": (_followup(), _utterance())},
        {"messages": (_utterance(), _followup(sequence=2))},
        {"messages": (_utterance(), _utterance(sequence=3))},
        {"messages": (_utterance(life_id="elsewhere"),)},
        {"messages": (_utterance(conversation_id="elsewhere"),)},
        {"messages": tuple(_utterance(sequence=n + 1) for n in range(101))},
    ],
)
def test_rejects_inconsistent_message_page(overrides):
    with pytest.raises(ValidationError):
        _page(**overrides)


@pytest.mark.parametrize(
    ("service", "route"),
    [("sophia", "/conversations/messages"), ("apollo", "/api/chat/messages")],
)
def test_contract_contains_exact_shared_schema(tmp_path, service, route):
    root = Path(__file__).resolve().parents[2]
    source = root / "contracts" / f"{service}.openapi.yaml"
    target = tmp_path / source.name
    target.write_bytes(source.read_bytes())
    render_conversation_contract(target)
    assert target.read_bytes() == source.read_bytes()
    spec = yaml.safe_load(source.read_text())
    for name, schema in conversation_components().items():
        assert spec["components"]["schemas"][name] == schema
    operation = spec["paths"][route]["get"]
    params = {p["name"]: p for p in operation["parameters"]}
    assert params["conversation_id"]["required"] is True
    assert params["limit"]["schema"]["maximum"] == 100
    assert params["after_sequence"]["schema"]["default"] == 0
    if service == "apollo":
        assert "502" in operation["responses"]
    response = operation["responses"]["200"]["content"]["application/json"]["schema"]
    Draft202012Validator({**response, "components": spec["components"]}).validate(
        _page().model_dump(mode="json")
    )


def test_generated_sophia_python_page_roundtrip(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "sdk/python/sophia"))
    sdk = import_module("logos_sophia_sdk.models")
    page = _page(
        life_id=" life-a",
        conversation_id=" conversation-a",
        messages=(
            _utterance(
                life_id=" life-a",
                conversation_id=" conversation-a",
                request_id=" request-a",
            ),
        ),
    )
    decoded = sdk.ConversationMessagePage.from_json(page.model_dump_json())
    assert ConversationMessagePage.model_validate_json(decoded.to_json()) == page
    with pytest.raises(ValidationError):
        sdk.ConversationMessagePage.from_dict({**decoded.to_dict(), "life_id": " \t"})
