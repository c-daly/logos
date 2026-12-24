"""Check SDK decoding of Sophia's current state, plans and CWM history."""

import json
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

ROOT = Path(__file__).resolve().parents[2]
TIMESTAMP = "2026-12-24T05:00:00+00:00"


@pytest.fixture
def contract() -> dict[str, Any]:
    spec: dict[str, Any] = yaml.safe_load(
        (ROOT / "contracts/sophia.openapi.yaml").read_text()
    )
    return spec


@pytest.fixture
def sdk(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(ROOT / "sdk/python/sophia"))
    return import_module("logos_sophia_sdk.models")


def validate_wire(
    contract: dict[str, Any], schema: dict[str, Any], payload: dict[str, Any]
) -> None:
    Draft202012Validator({"components": contract["components"], **schema}).validate(
        payload
    )


def test_structured_plan_request_and_ordered_response(
    contract: dict[str, Any], sdk: ModuleType
) -> None:
    operation = contract["paths"]["/plan"]["post"]
    request_schema = operation["requestBody"]["content"]["application/json"]["schema"]
    request = {
        "goal": {"description": "red block in bin", "target_state": "red_block_in_bin"},
        "correlation_id": "turn-1",
        "context": None,
    }
    validate_wire(contract, request_schema, request)
    with pytest.raises(ValidationError, match="is not of type 'object'"):
        validate_wire(contract, request_schema, {"goal": "red block in bin"})
    assert sdk.PlanRequest.from_dict(request).goal.target_state == "red_block_in_bin"

    response_schema = operation["responses"]["201"]["content"]["application/json"][
        "schema"
    ]
    response = {
        "plan": [
            {
                "id": "move_to_block",
                "name": "Move to red block",
                "type": "action",
                "action_type": "MOVE",
                "target": "red_block",
            },
            {
                "id": "grasp_block",
                "name": "Grasp red block",
                "type": "action",
                "action_type": "GRASP",
            },
        ],
        "goal": request["goal"],
        "plan_id": "plan-1",
        "created_at": TIMESTAMP,
    }
    validate_wire(contract, response_schema, response)
    result = sdk.PlanResponse.from_dict(response)
    assert result.plan_id == "plan-1"
    assert result.goal == request["goal"]
    assert [step.action_type for step in result.plan] == ["MOVE", "GRASP"]
    assert result.created_at.isoformat() == TIMESTAMP


@pytest.mark.parametrize("state", [{}, {"red_block": {"location": "bin"}}])
def test_state_is_current_snapshot(
    contract: dict[str, Any], sdk: ModuleType, state: dict[str, Any]
) -> None:
    operation = contract["paths"]["/state"]["get"]
    assert "parameters" not in operation
    response_schema = operation["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    response = {"state": state, "state_id": "current_state", "timestamp": TIMESTAMP}
    validate_wire(contract, response_schema, response)
    result = sdk.StateResponse.from_dict(response)
    assert result.state == state
    assert result.state_id == "current_state"
    assert result.timestamp.isoformat() == TIMESTAMP
    assert result.to_dict()["timestamp"] == result.timestamp
    validate_wire(contract, response_schema, json.loads(result.to_json()))
    assert sdk.StateResponse.from_json(result.to_json()) == result


@pytest.mark.parametrize(
    "route, operation_id, filters, model_type, record_timestamp",
    [
        (
            "/state/cwm",
            "listCwmStateHistory",
            {"model_type", "limit"},
            "CWM_A",
            TIMESTAMP,
        ),
        (
            "/cwm",
            "listPersistedCwmStates",
            {"types", "after_timestamp", "limit"},
            None,
            "",
        ),
    ],
)
def test_cwm_history_filters_and_served_records(
    contract: dict[str, Any],
    sdk: ModuleType,
    route: str,
    operation_id: str,
    filters: set[str],
    model_type: str | None,
    record_timestamp: str,
) -> None:
    operation = contract["paths"][route]["get"]
    assert operation["operationId"] == operation_id
    assert {parameter["name"] for parameter in operation["parameters"]} == filters
    response_schema = operation["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    response = {
        "states": [
            {
                "state_id": "cwm-a-1",
                "model_type": "CWM_A",
                "source": "sophia_api",
                "timestamp": record_timestamp,
                "confidence": 1.0,
                "status": "observed",
                "links": {},
                "tags": [],
                "data": {"derivation": "observed", "source": "sophia_api"},
            }
        ],
        "model_type": model_type,
        "total": 1,
    }
    validate_wire(contract, response_schema, response)
    result = sdk.CWMStateListResponse.from_dict(response)
    assert result.total == 1
    assert result.model_type == model_type
    assert result.states[0].timestamp == record_timestamp
    assert result.states[0].status == "observed"
    assert result.states[0].source == "sophia_api"
