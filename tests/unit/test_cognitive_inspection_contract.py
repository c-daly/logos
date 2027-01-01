"""Protect the wire contract and generated clients used by cognitive inspectors."""

from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from logos_observability.cognition import (
    ArtifactReference,
    AssociationCandidate,
    AssociationDetail,
    AssociationSupport,
    BaselineRun,
    BindingDetail,
    BodyDetail,
    CaseResult,
    CheckpointDetail,
    CognitiveCorrelation,
    ContextDetail,
    DeliveryDetail,
    EvidenceReference,
    GraphDetail,
    InspectionBrowsePage,
    InspectionBrowseScope,
    InspectionDetail,
    InspectionPage,
    InspectionReadback,
    InspectionRecord,
    InspectionScopeSummary,
    InspectionVector,
    InspectionVectorReadback,
    MaintenanceDetail,
    Measurement,
    ReceiptDetail,
    RunManifest,
)
from scripts.render_cognitive_inspection_schema import (
    contract_document,
    service_components,
)

ROOT = Path(__file__).resolve().parents[2]
GENERATION = "00000000000000000001:" + "a" * 64 + ":02"


def _validator(name: str) -> Draft202012Validator:
    document = yaml.safe_load(
        (ROOT / "contracts/schemas/cognitive-inspection.yaml").read_text()
    )
    return Draft202012Validator({"$ref": f"#/components/schemas/{name}", **document})


def test_shared_openapi_components_match_wire_models() -> None:
    shared = yaml.safe_load(
        (ROOT / "contracts/schemas/cognitive-inspection.yaml").read_text()
    )
    assert shared == contract_document()
    for service in ("sophia", "hermes"):
        spec = yaml.safe_load((ROOT / f"contracts/{service}.openapi.yaml").read_text())
        schemas = spec["components"]["schemas"]
        assert {name: schemas[name] for name in service_components(service)} == (
            service_components(service)
        )
        detail = schemas["InspectionRecord"]["properties"]["detail"]
        for kind, reference in detail["discriminator"]["mapping"].items():
            component = schemas[reference.rsplit("/", 1)[1]]
            assert "kind" in component["required"]
            assert component["properties"]["kind"]["const"] == kind


@pytest.mark.parametrize("service", ["sophia", "hermes"])
def test_new_routes_read_evidence_with_bounded_queries_and_authentication(
    service: str,
) -> None:
    spec = yaml.safe_load((ROOT / f"contracts/{service}.openapi.yaml").read_text())
    paths = spec["paths"]
    expected = {
        "/diagnostics/cognition/timeline": "InspectionPage",
        "/diagnostics/cognition/events/{record_id}": "InspectionRecord",
    }
    if service == "sophia":
        expected.update(
            {
                "/diagnostics/cognition/forecasts": "ForecastReport",
                "/diagnostics/cognition/scopes": "InspectionScopePage",
                "/diagnostics/cognition/browse": "InspectionBrowsePage",
                "/diagnostics/cognition/interactions": "InspectionPage",
                "/diagnostics/cognition/events/{record_id}/readback": "InspectionReadback",
                "/diagnostics/cognition/events/{record_id}/vectors": "InspectionVectorReadback",
            }
        )
    for path, response in expected.items():
        assert set(paths[path]) == {"get"}
        operation = paths[path]["get"]
        assert operation.get("security", spec.get("security")) == [{"bearerAuth": []}]
        assert {"403", "422", "503"} <= operation["responses"].keys()
        assert operation["responses"]["200"]["content"]["application/json"][
            "schema"
        ] == {"$ref": f"#/components/schemas/{response}"}
    params = {
        parameter["name"]: parameter
        for parameter in paths["/diagnostics/cognition/timeline"]["get"]["parameters"]
    }
    assert {"request_id", "life_id", "conversation_id", "cursor"} <= params.keys()
    assert params["limit"]["schema"]["maximum"] == 200
    assert params["after_sequence"]["schema"]["minimum"] == 0


@pytest.mark.parametrize("service", ["sophia", "hermes"])
def test_generated_clients_decode_all_stage_variants(
    service: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(ROOT / f"sdk/python/{service}"))
    sdk = import_module(f"logos_{service}_sdk.models")
    details: tuple[InspectionDetail, ...] = (
        ReceiptDetail(status="committed", whole_digest="outer"),
        GraphDetail(operation="query", candidate_count=0),
        BindingDetail(status="missing", bindings_complete=False),
        AssociationDetail(
            status="accepted",
            evidence=(
                AssociationSupport(
                    event_id="previous",
                    sequence=1,
                    whole_digest="supporting",
                ),
            ),
            matched_count=1,
            supporting_count=1,
            earlier_count=1,
            same_conversation_count=1,
            distinct_request_count=1,
            before_sequence=2,
            duration_ms=0.25,
        ),
        ContextDetail(disposition="consumed", generation=GENERATION),
        DeliveryDetail(status="redis_acknowledged", context_generation=GENERATION),
        MaintenanceDetail(job_type="rollup", status="queued"),
        CheckpointDetail(operation="restore", status="recovered", sequence=2),
        BodyDetail(operation="movement", status="completed", measured_effect=0.0),
    )
    records = tuple(
        InspectionRecord(
            record_id=f"record-{index}",
            producer=service,
            correlation=CognitiveCorrelation(
                life_id="life",
                conversation_id="conversation",
                request_id="request",
                event_id="source-event",
                sequence=2,
                occurred_at=datetime(2026, 12, 23, 12, 0, tzinfo=UTC),
                observed_at=datetime(2026, 12, 23, 12, 1, tzinfo=UTC),
            ),
            detail=detail,
            outcome="observed",
        )
        for index, detail in enumerate(details)
    )
    page = InspectionPage(records=records, high_watermark=2)
    decoded = sdk.InspectionPage.from_json(page.model_dump_json())
    assert decoded.high_watermark == 2
    assert [r.detail.actual_instance.kind for r in decoded.records] == [
        detail.kind for detail in details
    ]
    assert decoded.records[1].detail.actual_instance.candidate_count == 0
    assert decoded.records[3].detail.actual_instance.eligible_count is None
    assert decoded.records[3].detail.actual_instance.earlier_count == 1
    assert decoded.records[3].detail.actual_instance.duration_ms == 0.25
    assert decoded.records[4].detail.actual_instance.generation == GENERATION
    assert decoded.records[5].detail.actual_instance.context_generation == GENERATION
    assert decoded.records[3].detail.actual_instance.evidence[0].event_id == "previous"
    assert decoded.records[0].correlation.occurred_at.minute == 0
    assert decoded.records[0].correlation.observed_at.minute == 1
    _validator("InspectionPage").validate(decoded.to_dict())
    assert InspectionPage.model_validate_json(decoded.to_json()) == page


def test_readback_provenance_and_availability_are_separate() -> None:
    correlation = CognitiveCorrelation()
    with pytest.raises(ValidationError, match="requires a receipt"):
        InspectionReadback(
            record_id="record",
            correlation=correlation,
            availability="available",
            source="verified_retained",
        )
    with pytest.raises(ValidationError, match="cannot supply content"):
        InspectionReadback(
            record_id="record",
            correlation=correlation,
            availability="unavailable",
            source="unavailable",
            content={"label": "unknown origin"},
        )
    verified = InspectionReadback(
        record_id="record",
        correlation=correlation,
        availability="available",
        source="verified_retained",
        receipt=ReceiptDetail(status="committed", whole_digest="outer"),
        content=["actual retained member", {"value": 0}],
    )
    assert (
        InspectionReadback.model_validate_json(verified.model_dump_json()) == verified
    )


def test_forecast_bounds_and_optional_directions_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "sdk/python/sophia"))
    sdk = import_module("logos_sophia_sdk.models")
    spec = yaml.safe_load((ROOT / "contracts/sophia.openapi.yaml").read_text())
    validator = Draft202012Validator(
        {"$ref": "#/components/schemas/ForecastReport", **spec}
    )
    row = {
        "sequence": 4,
        "occurred_at": "2027-01-01T12:34:56Z",
        "kind": "action",
        "source": "replayed",
        "status": "abstained",
        "critic_positive": False,
        "support": 0,
        "actual": False,
    }
    data = {
        "life_id": "sample",
        "high_watermark": 5,
        "pending_rows": 0,
        "reviews": [row],
    }
    decoded = sdk.ForecastReport.from_dict(data)
    restored = sdk.ForecastReport.from_json(decoded.to_json()).to_dict()
    validator.validate(restored)
    assert restored == data
    assert not validator.is_valid({**data, "reviews": [{**row, "observed": {}}]})
    assert not validator.is_valid({**data, "reviews": [{**row, "probability": 1.1}]})


def test_browse_and_complex_vector_roundtrip_in_generated_sophia_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "sdk/python/sophia"))
    sdk = import_module("logos_sophia_sdk.models")
    summary = InspectionScopeSummary(
        through_sequence=8,
        occurrence_count=3,
        completed_count=3,
        first_sequence=2,
        last_sequence=8,
        first_occurred_at=datetime(2026, 12, 23, tzinfo=UTC),
        conversation_count=1,
        request_count=2,
        indexed_count=3,
        role_counts={"user": 1},
        experience_kind_counts={"observation": 1},
        source_counts={"hermes": 1},
        association_query_count=1,
        association_status_counts={"accepted": 1},
        graph_annotation_count=1,
        graph_result_count=1,
        graph_stored_node_count=2,
        graph_stored_edge_count=1,
    )
    page = InspectionBrowsePage(
        high_watermark=8,
        items=(
            InspectionBrowseScope(
                kind="conversation", id="c", life_id="life", summary=summary
            ),
        ),
    )
    generated = sdk.InspectionBrowsePage.from_json(page.model_dump_json())
    _validator("InspectionBrowsePage").validate(generated.to_dict())
    assert InspectionBrowsePage.model_validate_json(generated.to_json()) == page
    vector = InspectionVector(
        kind="outer_whole",
        index=0,
        width=2048,
        dtype="complex64",
        digest="whole",
        real=(0.25,) * 2048,
        imaginary=(-0.75,) * 2048,
    )
    readback = InspectionVectorReadback(
        record_id="event",
        correlation=CognitiveCorrelation(life_id="life"),
        availability="available",
        source="verified_retained",
        outer_whole_digest="whole",
        material_whole_digest="material",
        material_member_count=3,
        cue_member_count=1,
        vector=vector,
    )
    generated_vector = sdk.InspectionVectorReadback.from_json(
        readback.model_dump_json()
    )
    _validator("InspectionVectorReadback").validate(generated_vector.to_dict())
    assert (
        InspectionVectorReadback.model_validate_json(generated_vector.to_json())
        == readback
    )
    with pytest.raises(ValidationError, match="coordinates"):
        InspectionVector(
            kind="outer_whole",
            index=0,
            width=2048,
            dtype="complex64",
            digest="x",
            real=(0.0,),
        )


def test_historical_absence_and_measured_empty_association_candidates_differ() -> None:
    old = AssociationDetail(status="miss")
    empty = AssociationDetail(
        status="miss",
        candidates=(),
        recall_minimum=0.999999,
        score_availability="unavailable",
    )
    assert old.candidates is None and empty.candidates == ()
    candidate = AssociationCandidate(
        event_id="older",
        sequence=7,
        whole_digest="digest",
        disposition="excluded_conversation",
    )
    observed = AssociationDetail(
        status="miss", candidates=(candidate,), score_availability="unavailable"
    )
    assert observed.candidates is not None
    assert observed.candidates[0].score is None
    _validator("AssociationDetail").validate(observed.model_dump(mode="json"))


def test_exported_readback_schema_enforces_provenance_conditions() -> None:
    validator = _validator("InspectionReadback")
    common = {"record_id": "record", "correlation": {}}
    receipt = ReceiptDetail(status="committed").model_dump(mode="json")
    verified = {
        **common,
        "availability": "available",
        "source": "verified_retained",
        "receipt": receipt,
        "content": None,
    }
    unavailable = {
        **common,
        "availability": "unavailable",
        "source": "unavailable",
    }
    assert validator.is_valid(verified)
    assert validator.is_valid(unavailable)
    assert validator.is_valid({**unavailable, "content": None})
    assert validator.is_valid({**verified, "source": "journal", "receipt": None})
    assert not validator.is_valid({**verified, "receipt": None})
    assert not validator.is_valid(
        {key: value for key, value in verified.items() if key != "receipt"}
    )
    assert not validator.is_valid({**verified, "availability": "partial"})
    assert not validator.is_valid({**unavailable, "content": {"unverified": True}})
    assert not validator.is_valid({**unavailable, "availability": "available"})


def test_exported_vector_schema_enforces_provenance_conditions() -> None:
    validator = _validator("InspectionVectorReadback")
    common = {"record_id": "record", "correlation": {}}
    vector = {
        "kind": "outer_whole",
        "index": 0,
        "width": 1,
        "dtype": "float32",
        "digest": "outer",
        "real": [0.25],
    }
    composition = {
        "outer_whole_digest": "outer",
        "material_whole_digest": "material",
        "material_member_count": 0,
        "cue_member_count": 0,
        "vector": vector,
    }
    verified = {
        **common,
        **composition,
        "source": "verified_retained",
        "availability": "available",
    }
    unavailable = {**common, "source": "unavailable", "availability": "unavailable"}
    assert validator.is_valid(verified)
    assert validator.is_valid(unavailable)
    assert validator.is_valid({**unavailable, "vector": None})
    for field in composition:
        assert not validator.is_valid({**verified, field: None})
        assert not validator.is_valid(
            {key: value for key, value in verified.items() if key != field}
        )
    assert not validator.is_valid({**verified, "availability": "partial"})
    assert not validator.is_valid({**unavailable, "availability": "available"})
    assert not validator.is_valid({**unavailable, "vector": vector})


def test_new_optional_fields_preserve_existing_sdk_array_item_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "sdk/python/sophia"))
    sdk = import_module("logos_sophia_sdk.models")
    with pytest.raises(ValidationError):
        sdk.CWMAGraphData(violations=[None])
    with pytest.raises(ValidationError):
        sdk.CWMGImaginedData(assumptions=[None])


def test_baseline_artifact_retains_failure_and_independent_unit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    digest = "b" * 64
    run = BaselineRun(
        manifest=RunManifest(
            run_id="fixed-run",
            corpus_version="corpus-1",
            protocol_version="protocol-1",
            profile="ordinary-cpu",
            started_at=datetime(2026, 12, 23, tzinfo=UTC),
            revisions={"sophia": "commit"},
            artifacts=(
                ArtifactReference(
                    id="raw-evidence",
                    path="artifacts/case.json",
                    sha256=digest,
                    media_type="application/json",
                ),
            ),
        ),
        cases=(
            CaseResult(
                case_id="cue-ablation",
                family_id="independent-history",
                capability_id="association",
                intervention="no-associative-evidence",
                outcome="failed",
                expected={"status": "miss"},
                observed={"status": "guessed"},
                measurements=(Measurement(name="latency", value=0.2, unit="s"),),
                evidence=(
                    EvidenceReference(
                        kind="artifact", id="raw-evidence", digest=digest
                    ),
                ),
            ),
        ),
    )
    assert BaselineRun.model_validate_json(run.model_dump_json()) == run
    monkeypatch.syspath_prepend(str(ROOT / "sdk/python/sophia"))
    sdk = import_module("logos_sophia_sdk.models")
    decoded = sdk.BaselineRun.from_json(run.model_dump_json())
    assert decoded.cases[0].family_id == "independent-history"
    assert decoded.cases[0].outcome == "failed"
    assert decoded.cases[0].observed == {"status": "guessed"}
    assert decoded.manifest.artifacts[0].sha256 == digest
    _validator("BaselineRun").validate(decoded.to_dict())
    assert BaselineRun.model_validate_json(decoded.to_json()) == run
