"""Wire models for cognitive investigation and reproducible qualification.

These models carry observations and references supplied by their owning service.
Missing measurements remain absent, and an inspection record does not constitute
evidence that its referenced content was independently verified or used.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    JsonValue,
    StringConstraints,
    model_validator,
)

Identifier = Annotated[str, StringConstraints(min_length=1)]
Count = Annotated[int, Field(ge=0)]
Sequence = Annotated[int, Field(gt=0)]
Availability = Literal["available", "partial", "unavailable", "uninstrumented"]
ScopeKind = Literal["life", "conversation", "request"]


class EvidenceReference(BaseModel):
    """Opaque identity, qualified by source and relationship where known."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Identifier
    id: Identifier
    life_id: Identifier | None = None
    digest: Identifier | None = None
    label: str | None = None
    relation: str | None = None


class CognitiveCorrelation(BaseModel):
    """Separate causal identities, admission ordering and wall-clock time."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    life_id: Identifier | None = None
    conversation_id: Identifier | None = None
    request_id: Identifier | None = None
    event_id: Identifier | None = None
    attempt: Sequence | None = None
    sequence: Sequence | None = None
    occurred_at: AwareDatetime | None = None
    produced_at: AwareDatetime | None = None
    observed_at: AwareDatetime | None = None
    related_event_ids: tuple[Identifier, ...] = ()
    trace_id: Identifier | None = None
    span_id: Identifier | None = None
    run_id: Identifier | None = None
    case_id: Identifier | None = None


class ReceiptDetail(BaseModel):
    """Admission receipt and metadata. Material is requested separately."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["receipt"] = "receipt"
    experience_kind: Identifier | None = None
    source: Identifier | None = None
    role: Identifier | None = None
    codec_version: Identifier | None = None
    whole_digest: Identifier | None = None
    material_digest: Identifier | None = None
    material_members_digest: Identifier | None = None
    cue_members_digest: Identifier | None = None
    time_digest: Identifier | None = None
    status: Identifier


class GraphMention(BaseModel):
    """A mention resolved to a specific graph object."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    index: Count
    name: str
    node_uuid: Identifier


class GraphDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["graph"] = "graph"
    operation: Identifier
    node_ids: tuple[Identifier, ...] = ()
    edge_ids: tuple[Identifier, ...] = ()
    resolved_mentions: tuple[GraphMention, ...] = ()
    candidate_count: Count | None = None
    selected: EvidenceReference | None = None
    distance: FiniteFloat | None = None
    distance_measure: Identifier | None = None
    cutoff: FiniteFloat | None = None


class BindingReference(BaseModel):
    """A version-identifying represented graph binding, without raw vectors."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    binding_id: Identifier
    node_uuid: Identifier
    name: str | None = None
    node_type: str | None = None
    meaning_digest: Identifier | None = None
    representation: Identifier
    vector_digest: Identifier
    established_event_id: Identifier | None = None


class BindingDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["binding"] = "binding"
    status: Identifier
    binding: BindingReference | None = None
    bindings: tuple[BindingReference, ...] = ()
    bindings_complete: bool | None = None


class AssociationSupport(BaseModel):
    """Retained occurrence cited as eligible association evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: Identifier
    proposal_event_id: Identifier | None = None
    sequence: Sequence
    whole_digest: Identifier
    material_members_digest: Identifier | None = None
    cue_members_digest: Identifier | None = None


class AssociationMention(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    node_uuid: Identifier
    name: str
    type: str


class AssociationContribution(BaseModel):
    """Actual contribution from one decoded supporting occurrence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: Identifier
    annotation_event_id: Identifier
    sequence: Sequence
    whole_digest: Identifier
    occurred_at: AwareDatetime
    source: Identifier
    role: Identifier
    text: str | None = None
    mentions: tuple[AssociationMention, ...] = ()


class AssociationDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["association"] = "association"
    status: Identifier
    cues: tuple[BindingReference, ...] = ()
    associated: BindingReference | None = None
    evidence: tuple[AssociationSupport, ...] = ()
    matched_count: Count | None = None
    supporting_count: Count | None = None
    earlier_count: Count | None = None
    same_conversation_count: Count | None = None
    distinct_request_count: Count | None = None
    eligible_count: Count | None = None
    candidate_count: Count | None = None
    distinct_extra_count: Count | None = None
    contribution: AssociationContribution | None = None
    reason: str | None = None
    before_sequence: Sequence | None = None
    qualification_rule: str | None = None
    evidence_truncated: bool = False
    duration_ms: FiniteFloat | None = None


class ContextDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["context"] = "context"
    disposition: Identifier
    generation: Identifier | None = None
    status: Identifier | None = None
    hcg_references: tuple[EvidenceReference, ...] = ()
    association_references: tuple[EvidenceReference, ...] = ()
    provider_request_id: Identifier | None = None
    response_id: Identifier | None = None
    prepared_input: JsonValue = None


class DeliveryDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["delivery"] = "delivery"
    status: Identifier
    queue_event_id: Identifier | None = None
    provider_request_id: Identifier | None = None
    source: Identifier | None = None
    role: Identifier | None = None
    payload_kind: Identifier | None = None
    context_generation: Identifier | None = None


class MaintenanceDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["maintenance"] = "maintenance"
    job_type: Identifier
    status: Identifier
    job_id: Identifier | None = None
    node_ids: tuple[Identifier, ...] = ()
    edge_ids: tuple[Identifier, ...] = ()
    duration_ms: FiniteFloat | None = None


class CheckpointDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["checkpoint"] = "checkpoint"
    operation: Identifier
    status: Identifier
    generation: Identifier | None = None
    sequence: Sequence | None = None
    size_bytes: Count | None = None
    replayed_count: Count | None = None
    recovered: bool | None = None
    duration_ms: FiniteFloat | None = None


class BodyDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["body"] = "body"
    operation: Identifier
    status: Identifier
    goal: EvidenceReference | None = None
    candidates: tuple[EvidenceReference, ...] = ()
    selected: EvidenceReference | None = None
    intent: EvidenceReference | None = None
    observation: EvidenceReference | None = None
    measured_effect: FiniteFloat | None = None
    effect_unit: Identifier | None = None


InspectionDetail = Annotated[
    ReceiptDetail
    | GraphDetail
    | BindingDetail
    | AssociationDetail
    | ContextDetail
    | DeliveryDetail
    | MaintenanceDetail
    | CheckpointDetail
    | BodyDetail,
    Field(discriminator="kind"),
]


class InspectionRecord(BaseModel):
    """One producer-owned observed stage and its actual source references."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    record_id: Identifier
    producer: Identifier
    correlation: CognitiveCorrelation
    availability: Availability = "available"
    outcome: Identifier
    reason: str | None = None
    references: tuple[EvidenceReference, ...] = ()
    detail: InspectionDetail


class InspectionPage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    records: tuple[InspectionRecord, ...] = ()
    next_cursor: Identifier | None = None
    high_watermark: Count | None = None
    availability: Availability = "available"
    reason: str | None = None


class InspectionScope(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: ScopeKind
    id: Identifier
    label: str | None = None
    life_id: Identifier | None = None
    conversation_id: Identifier | None = None
    high_watermark: Count | None = None


class InspectionScopePage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    scopes: tuple[InspectionScope, ...] = ()
    next_cursor: Identifier | None = None
    availability: Availability = "available"
    reason: str | None = None


class InspectionReadback(BaseModel):
    """Separate decoded retained evidence from recorded journal material."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        json_schema_extra={
            "if": {"properties": {"source": {"const": "verified_retained"}}},
            "then": {
                "required": ["receipt"],
                "properties": {
                    "receipt": {"type": "object"},
                    "availability": {"const": "available"},
                },
            },
            "else": {
                "if": {"properties": {"source": {"const": "unavailable"}}},
                "then": {
                    "properties": {
                        "content": {"type": "null"},
                        "availability": {"not": {"const": "available"}},
                    },
                },
            },
        },
    )

    schema_version: Literal[1] = 1
    record_id: Identifier
    correlation: CognitiveCorrelation
    availability: Availability
    reason: str | None = None
    source: Literal["verified_retained", "journal", "unavailable"]
    receipt: ReceiptDetail | None = None
    content: JsonValue = None

    @model_validator(mode="after")
    def verify_readback_provenance(self) -> InspectionReadback:
        if self.source == "verified_retained" and (
            self.receipt is None or self.availability != "available"
        ):
            raise ValueError("verified retained readback requires a receipt")
        if self.source == "unavailable" and (
            self.content is not None or self.availability == "available"
        ):
            raise ValueError("unavailable readback cannot supply content")
        return self


class ArtifactReference(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: Identifier
    path: Identifier
    sha256: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    media_type: Identifier


class RunManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    run_id: Identifier
    corpus_version: Identifier
    protocol_version: Identifier
    profile: Identifier
    started_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    revisions: dict[str, str]
    artifacts: tuple[ArtifactReference, ...] = ()
    settings: dict[str, JsonValue] = Field(default_factory=dict)


class Measurement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Identifier
    value: FiniteFloat
    unit: Identifier


class CaseResult(BaseModel):
    """Observed outcome for one case and intervention in an independent family."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: Identifier
    family_id: Identifier
    capability_id: Identifier
    intervention: Identifier
    outcome: Literal[
        "passed", "failed", "abstained", "unmeasured", "error", "integrity_violation"
    ]
    expected: JsonValue = None
    observed: JsonValue = None
    reason: str | None = None
    measurements: tuple[Measurement, ...] = ()
    evidence: tuple[EvidenceReference, ...] = ()


class BaselineRun(BaseModel):
    """Run identity and case outcomes, kept alongside immutable artifacts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    manifest: RunManifest
    cases: tuple[CaseResult, ...]
