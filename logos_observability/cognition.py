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


class AssociationCandidate(BaseModel):
    """One actual decoded occurrence returned by the associative recall pass."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: Identifier
    proposal_event_id: Identifier | None = None
    sequence: Sequence
    whole_digest: Identifier
    material_members_digest: Identifier | None = None
    cue_members_digest: Identifier | None = None
    conversation_id: Identifier | None = None
    request_id: Identifier | None = None
    source: Identifier | None = None
    role: Identifier | None = None
    disposition: Identifier
    reason: str | None = None
    extras: tuple[BindingReference, ...] = ()
    extras_truncated: bool = False
    score: FiniteFloat | None = None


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
    candidates: tuple[AssociationCandidate, ...] | None = None
    candidates_truncated: bool = False
    candidates_omitted_count: Count | None = None
    recall_minimum: FiniteFloat | None = None
    score_availability: Availability | None = None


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


class InspectionScopeSummary(BaseModel):
    """Counts of owned journal metadata through a captured admission watermark."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    through_sequence: Count
    occurrence_count: Count
    completed_count: Count
    first_sequence: Sequence | None = None
    last_sequence: Sequence | None = None
    first_occurred_at: AwareDatetime | None = None
    last_occurred_at: AwareDatetime | None = None
    conversation_count: Count
    request_count: Count
    indexed_count: Count
    role_counts: dict[str, Count]
    experience_kind_counts: dict[str, Count]
    source_counts: dict[str, Count]
    counts_truncated: bool = False
    association_query_count: Count
    association_status_counts: dict[str, Count]
    graph_annotation_count: Count
    graph_result_count: Count
    graph_stored_node_count: Count
    graph_stored_edge_count: Count

    @model_validator(mode="after")
    def verify_summary_counts(self) -> InspectionScopeSummary:
        if (
            self.completed_count > self.occurrence_count
            or self.indexed_count > self.occurrence_count
            or self.association_query_count > self.occurrence_count
            or sum(self.association_status_counts.values())
            > self.association_query_count
            or self.graph_annotation_count > self.occurrence_count
            or self.graph_result_count > self.graph_annotation_count
        ):
            raise ValueError("scope summary counts disagree with their coverage")
        if (self.first_sequence is None) != (self.last_sequence is None):
            raise ValueError("scope sequence range must be complete when present")
        if self.first_sequence is not None and self.last_sequence is not None:
            if not self.first_sequence <= self.last_sequence <= self.through_sequence:
                raise ValueError("scope sequence range disagrees with watermark")
        return self


class InspectionBrowseScope(BaseModel):
    """One browsable life, conversation or request and its owned evidence summary."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: ScopeKind
    id: Identifier
    life_id: Identifier | None = None
    conversation_id: Identifier | None = None
    summary: InspectionScopeSummary


class InspectionBrowsePage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    items: tuple[InspectionBrowseScope, ...] = ()
    next_cursor: Identifier | None = None
    high_watermark: Count | None = None
    availability: Availability = "available"
    reason: str | None = None


VectorKind = Literal[
    "outer_whole", "material_whole", "material_member", "cue_member", "time"
]


class InspectionVector(BaseModel):
    """A single actual vector selected from a verified retained occurrence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: VectorKind
    index: Count
    width: Annotated[int, Field(gt=0, le=2048)]
    dtype: Identifier
    digest: Identifier
    real: tuple[FiniteFloat, ...]
    imaginary: tuple[FiniteFloat, ...] | None = None

    @model_validator(mode="after")
    def verify_coordinates(self) -> InspectionVector:
        if len(self.real) != self.width or (
            self.imaginary is not None and len(self.imaginary) != self.width
        ):
            raise ValueError("vector coordinates disagree with width")
        if (self.imaginary is not None) != self.dtype.startswith("complex"):
            raise ValueError("complex coordinates disagree with dtype")
        if self.kind in ("outer_whole", "material_whole", "time") and self.index != 0:
            raise ValueError("whole and time representations must use index zero")
        return self


class InspectionVectorReadback(BaseModel):
    """Verified occurrence composition and one selected vector, with bounded wire output."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        json_schema_extra={
            "if": {"properties": {"source": {"const": "verified_retained"}}},
            "then": {
                "required": [
                    "outer_whole_digest",
                    "material_whole_digest",
                    "material_member_count",
                    "cue_member_count",
                    "vector",
                ],
                "properties": {
                    "availability": {"const": "available"},
                    "outer_whole_digest": {"type": "string"},
                    "material_whole_digest": {"type": "string"},
                    "material_member_count": {"type": "integer"},
                    "cue_member_count": {"type": "integer"},
                    "vector": {"type": "object"},
                },
            },
            "else": {
                "properties": {
                    "availability": {"not": {"const": "available"}},
                    "vector": {"type": "null"},
                },
            },
        },
    )

    schema_version: Literal[1] = 1
    record_id: Identifier
    correlation: CognitiveCorrelation
    availability: Availability
    reason: str | None = None
    source: Literal["verified_retained", "unavailable"]
    codec_version: Identifier | None = None
    outer_whole_digest: Identifier | None = None
    material_whole_digest: Identifier | None = None
    material_member_count: Count | None = None
    cue_member_count: Count | None = None
    vector: InspectionVector | None = None

    @model_validator(mode="after")
    def verify_source(self) -> InspectionVectorReadback:
        if self.source == "verified_retained" and (
            self.availability != "available"
            or self.vector is None
            or self.outer_whole_digest is None
            or self.material_whole_digest is None
            or self.material_member_count is None
            or self.cue_member_count is None
        ):
            raise ValueError(
                "verified vector readback requires actual occurrence material"
            )
        if self.source == "unavailable" and (
            self.availability == "available" or self.vector is not None
        ):
            raise ValueError("unavailable vector readback cannot supply a vector")
        if self.vector is not None:
            if (
                self.vector.kind == "outer_whole"
                and self.vector.digest != self.outer_whole_digest
            ):
                raise ValueError("outer vector digest disagrees with occurrence")
            if (
                self.vector.kind == "material_whole"
                and self.vector.digest != self.material_whole_digest
            ):
                raise ValueError("material vector digest disagrees with occurrence")
            if self.vector.kind == "material_member" and (
                self.material_member_count is None
                or self.vector.index >= self.material_member_count
            ):
                raise ValueError("material member lies outside occurrence")
            if self.vector.kind == "cue_member" and (
                self.cue_member_count is None
                or self.vector.index >= self.cue_member_count
            ):
                raise ValueError("cue member lies outside occurrence")
        return self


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
