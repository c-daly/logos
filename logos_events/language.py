"""Versioned Sophia-to-Hermes handoff for selected communicative meaning.

The decision is an immutable occurrence. Redis can project its canonical bytes
for an exact request; the durable experience and its references remain the
authority. Validation here checks the wire structure and reference consistency.
The cognitive producer checks the referenced evidence.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

MAX_DECISION_BYTES = 65_536
MAX_FOLLOWUP_BYTES = MAX_DECISION_BYTES + 4_096
# Rendering may escape each source character into six printable characters,
# plus explanatory text for each claim. Allow ample space above that bound.
MAX_REALIZATION_TEXT_CHARS = 8 * MAX_DECISION_BYTES
Identifier = Annotated[
    str, StringConstraints(min_length=1, max_length=512, pattern=r"\S")
]
Label = Annotated[str, StringConstraints(min_length=1, max_length=1024, pattern=r"\S")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Sequence = Annotated[int, Field(gt=0)]
Generation = Annotated[str, StringConstraints(pattern=r"^[0-9]{20}:[0-9a-f]{64}:00$")]
LiteralValue = Annotated[str, StringConstraints(max_length=4096)] | int | float | bool
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _canonical(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _request_token(conversation_id: str, request_id: str) -> str:
    return hashlib.sha256(
        _canonical([conversation_id, request_id]).encode()
    ).hexdigest()


def user_generation(
    conversation_id: str, request_id: str, occurred_at: datetime
) -> str:
    """Derive the existing Hermes user-stage context generation exactly."""
    if occurred_at.utcoffset() is None:
        raise ValueError("user observation requires an aware timestamp")
    elapsed = occurred_at.astimezone(UTC) - _EPOCH
    micros = (
        elapsed.days * 86_400 + elapsed.seconds
    ) * 1_000_000 + elapsed.microseconds
    if micros < 0:
        raise ValueError("user observation precedes the supported epoch")
    return f"{micros:020d}:{_request_token(conversation_id, request_id)}:00"


def user_observation_id(conversation_id: str, request_id: str) -> str:
    """Identity of the originating raw Hermes user-observation occurrence."""
    token = _request_token(conversation_id, request_id)
    return str(uuid5(NAMESPACE_URL, f"hermes:{token}:user-observation"))


def user_proposal_id(conversation_id: str, request_id: str) -> str:
    """Identify the Hermes user proposal associated with one raw observation."""
    token = _request_token(conversation_id, request_id)
    return str(uuid5(NAMESPACE_URL, f"hermes:{token}:user-proposal"))


def assistant_output_id(conversation_id: str, request_id: str) -> str:
    """Identity of the original Hermes assistant output for the request."""
    token = _request_token(conversation_id, request_id)
    return str(uuid5(NAMESPACE_URL, f"hermes:{token}:assistant-output"))


def decision_key(
    life_id: str, conversation_id: str, request_id: str, user_generation: str
) -> str:
    """A separate projection key for one exact observation in one continuing life."""
    token = hashlib.sha256(
        _canonical([life_id, conversation_id, request_id, user_generation]).encode()
    ).hexdigest()
    return f"sophia:language-decision:v1:{token}"


def first_decision_id(
    life_id: str, conversation_id: str, request_id: str, user_generation: str
) -> str:
    """Stable ID for the initial decision, including after projection expiry."""
    key = decision_key(life_id, conversation_id, request_id, user_generation)
    return str(uuid5(NAMESPACE_URL, key))


def followup_action_id(
    life_id: str, decision_id: str, foreground_output_event_id: str
) -> str:
    """Stable identity for one selected follow-up to a retained foreground output."""
    material = _canonical([life_id, decision_id, foreground_output_event_id])
    return str(uuid5(NAMESPACE_URL, f"sophia:language-followup:v1:{material}"))


def followup_output_id(action_id: str) -> str:
    """Stable journal identity of the utterance produced for a retained action."""
    return f"followup-output:{action_id}"


class _WireModel(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", strict=True, allow_inf_nan=False
    )


class RelationIntent(_WireModel):
    """Request the other endpoint of an exact, directed recorded relation."""

    kind: Literal["relation_lookup"] = "relation_lookup"
    anchor_name: Label
    relation: Identifier
    direction: Literal["outgoing", "incoming"] = "outgoing"

    @model_validator(mode="after")
    def validate_labels(self) -> RelationIntent:
        if (
            self.anchor_name != self.anchor_name.strip()
            or self.relation != self.relation.strip()
        ):
            raise ValueError("relation intent labels must be trimmed")
        return self


class SharedMentionIntent(_WireModel):
    """Ask which additional grounded mention occurred with the supplied cues."""

    kind: Literal["shared_mention"] = "shared_mention"
    cue_names: Annotated[tuple[Label, ...], Field(min_length=1, max_length=16)]

    @model_validator(mode="after")
    def validate_cues(self) -> SharedMentionIntent:
        if any(name != name.strip() for name in self.cue_names):
            raise ValueError("cue labels must be trimmed")
        if len({name.casefold() for name in self.cue_names}) != len(self.cue_names):
            raise ValueError("cue names must be distinct")
        return self


class CommunicativeIntent(_WireModel):
    """An optional caller-supplied question shape, with no proposed answer."""

    version: Literal[1] = 1
    query: Annotated[RelationIntent | SharedMentionIntent, Field(discriminator="kind")]

    @field_validator("version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("communicative intent version must be an integer")
        return value


class EntityTerm(_WireModel):
    kind: Literal["entity"] = "entity"
    ref: Identifier
    label: Label


class LiteralTerm(_WireModel):
    kind: Literal["literal"] = "literal"
    value: LiteralValue
    unit: Label | None = None

    @model_validator(mode="after")
    def validate_unit(self) -> LiteralTerm:
        if self.unit is not None and type(self.value) not in (int, float):
            raise ValueError("a unit requires a numeric literal")
        return self


Term = Annotated[EntityTerm | LiteralTerm, Field(discriminator="kind")]


class OccurrenceEvidence(_WireModel):
    kind: Literal["occurrence"] = "occurrence"
    ref: Identifier
    life_id: Identifier
    event_id: Identifier
    sequence: Sequence
    whole_digest: Digest
    material_members_digest: Digest


class GraphEvidence(_WireModel):
    kind: Literal["graph"] = "graph"
    ref: Identifier
    record_id: Identifier
    record_kind: Literal["node", "edge", "fact"]
    snapshot_digest: Digest
    source_event_id: Identifier | None = None


Evidence = Annotated[OccurrenceEvidence | GraphEvidence, Field(discriminator="kind")]


class DirectedClaim(_WireModel):
    """One subject-predicate-object meaning selected by Sophia."""

    claim_id: Identifier
    subject: EntityTerm
    predicate: EntityTerm
    object: Term
    polarity: Literal["positive", "negative"] = "positive"
    certainty: Literal["asserted", "probable", "possible"] = "asserted"
    scope: Literal["world", "record", "shared_mention"] = "world"
    attribution: Label | None = None
    valid_from: AwareDatetime | None = None
    valid_until: AwareDatetime | None = None
    support_refs: Annotated[tuple[Identifier, ...], Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def validate_claim(self) -> DirectedClaim:
        if self.scope != "world" and self.attribution is None:
            raise ValueError("record and shared-mention claims require attribution")
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_from > self.valid_until
        ):
            raise ValueError("claim validity interval is inverted")
        if len(set(self.support_refs)) != len(self.support_refs):
            raise ValueError("claim support references must be unique")
        return self


class InformAct(_WireModel):
    kind: Literal["inform"] = "inform"
    claims: Annotated[tuple[DirectedClaim, ...], Field(min_length=1, max_length=16)]


class AbstainAct(_WireModel):
    kind: Literal["abstain"] = "abstain"
    reason: Literal[
        "insufficient_evidence", "conflicting_evidence", "ambiguous_reference"
    ]


class DeferAct(_WireModel):
    kind: Literal["defer"] = "defer"
    reason: Label


LanguageAct = Annotated[InformAct | AbstainAct | DeferAct, Field(discriminator="kind")]


class LanguageDecision(_WireModel):
    """A request-bound selection of meaning, abstention or deferral."""

    version: Literal[1] = 1
    decision_id: Identifier
    life_id: Identifier
    conversation_id: Identifier
    request_id: Identifier
    user_event_id: Identifier
    user_generation: Generation
    based_on_sequence: Sequence
    decided_at: AwareDatetime
    supersedes: Identifier | None = None
    act: LanguageAct
    evidence: Annotated[tuple[Evidence, ...], Field(max_length=64)] = ()

    @field_validator("version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("language decision version must be an integer")
        return value

    @model_validator(mode="after")
    def validate_decision(self) -> LanguageDecision:
        micros, token, _ = self.user_generation.split(":")
        if token != _request_token(self.conversation_id, self.request_id):
            raise ValueError("generation belongs to a different request")
        try:
            observed_at = _EPOCH + timedelta(microseconds=int(micros))
        except OverflowError as exc:
            raise ValueError("unsupported user generation timestamp") from exc
        if self.decided_at < observed_at:
            raise ValueError("decision predates the user observation")
        if self.user_event_id != user_observation_id(
            self.conversation_id, self.request_id
        ):
            raise ValueError("user event does not identify the originating observation")
        initial_id = first_decision_id(
            self.life_id, self.conversation_id, self.request_id, self.user_generation
        )
        if self.supersedes is None and self.decision_id != initial_id:
            raise ValueError("initial decision ID must identify this exact generation")
        if self.supersedes is not None and self.decision_id in (
            self.supersedes,
            initial_id,
        ):
            raise ValueError("a revision requires a distinct decision ID")

        refs = {item.ref for item in self.evidence}
        if len(refs) != len(self.evidence):
            raise ValueError("evidence reference identities must be unique")
        for item in self.evidence:
            if isinstance(item, OccurrenceEvidence) and (
                item.life_id != self.life_id or item.sequence > self.based_on_sequence
            ):
                raise ValueError(
                    "occurrence evidence is outside the decision's life or sequence"
                )
        if isinstance(self.act, InformAct):
            claims = self.act.claims
            if len({claim.claim_id for claim in claims}) != len(claims):
                raise ValueError("claim identities must be unique")
            for claim in claims:
                if not set(claim.support_refs).issubset(refs):
                    raise ValueError("claim references unavailable evidence")
        if len(self.canonical_json().encode()) > MAX_DECISION_BYTES:
            raise ValueError("language decision exceeds the byte limit")
        return self

    def canonical_json(self) -> str:
        """Canonical serialized string (UTF-8 on the wire) used for retention and delivery."""
        return _canonical(self.model_dump(mode="json"))

    def digest(self) -> str:
        """SHA-256 identity of the exact canonical decision content."""
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()


class LanguageRealizationRequest(_WireModel):
    """Carry selected meaning without changing its canonical lexical form."""

    version: Literal[1] = 1
    decision_json: Annotated[
        str, StringConstraints(min_length=1, max_length=MAX_DECISION_BYTES)
    ] = Field(
        description=(
            "Exact canonical LanguageDecision JSON as a string, preserving each "
            "timestamp, numeric spelling and Unicode character for the decision digest."
        )
    )

    @field_validator("version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("language realization request version must be an integer")
        return value

    @model_validator(mode="after")
    def validate_decision_json(self) -> LanguageRealizationRequest:
        self.selected_decision()
        return self

    def selected_decision(self) -> LanguageDecision:
        """Validate the complete decision and its exact canonical spelling."""
        if len(self.decision_json.encode("utf-8")) > MAX_DECISION_BYTES:
            raise ValueError("language decision exceeds the byte limit")
        try:
            decision = LanguageDecision.model_validate_json(self.decision_json)
        except ValueError as error:
            raise ValueError(
                "decision_json must contain a valid LanguageDecision"
            ) from error
        if self.decision_json != decision.canonical_json():
            raise ValueError(
                "decision_json must be exact canonical LanguageDecision JSON"
            )
        return decision


class LanguageRealization(_WireModel):
    """Linguistic realization of a selected decision, with source identity."""

    version: Literal[1] = 1
    decision_id: Identifier
    decision_digest: Digest
    renderer_version: Identifier
    text: Annotated[
        str,
        StringConstraints(
            min_length=1, max_length=MAX_REALIZATION_TEXT_CHARS, pattern=r"\S"
        ),
    ]

    @field_validator("version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("language realization version must be an integer")
        return value


class FollowupCommunication(_WireModel):
    """Sophia's selected action to communicate an initial informative decision.

    The retained decision and foreground output identify the basis of the
    action. Receipt verification belongs to Sophia. Rendering and delivery of
    the selected action are separate events.
    """

    version: Literal[1] = 1
    action_id: Identifier
    decision: LanguageDecision
    decision_sequence: Sequence
    foreground_output_event_id: Identifier
    foreground_output_sequence: Sequence
    based_on_sequence: Sequence
    selected_at: AwareDatetime

    @field_validator("version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("follow-up communication version must be an integer")
        return value

    @model_validator(mode="after")
    def validate_action(self) -> FollowupCommunication:
        decision = self.decision
        if decision.supersedes is not None or decision.act.kind != "inform":
            raise ValueError("follow-up requires an initial informative decision")
        if self.foreground_output_event_id != assistant_output_id(
            decision.conversation_id, decision.request_id
        ):
            raise ValueError("foreground output must identify the decision's request")
        if self.action_id != followup_action_id(
            decision.life_id, decision.decision_id, self.foreground_output_event_id
        ):
            raise ValueError(
                "follow-up action ID must identify this decision and output"
            )
        if self.decision_sequence <= decision.based_on_sequence:
            raise ValueError("decision sequence must follow its recorded basis")
        if self.decision_sequence == self.foreground_output_sequence:
            raise ValueError(
                "decision and foreground output sequences must be distinct"
            )
        if self.based_on_sequence < max(
            self.decision_sequence, self.foreground_output_sequence
        ):
            raise ValueError("follow-up basis must include the decision and output")
        if self.selected_at < decision.decided_at:
            raise ValueError("follow-up selection predates the decision")
        if len(self.canonical_json().encode()) > MAX_FOLLOWUP_BYTES:
            raise ValueError("follow-up communication exceeds the byte limit")
        return self

    def canonical_json(self) -> str:
        """Canonical serialized action for retention and later realization."""
        return _canonical(self.model_dump(mode="json"))

    def digest(self) -> str:
        """SHA-256 identity of the exact canonical action content."""
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()


class ConversationUtterance(_WireModel):
    """An admitted conversation utterance, identified by its journal occurrence."""

    event_id: Identifier
    life_id: Identifier
    conversation_id: Identifier
    request_id: Identifier
    sequence: Sequence
    role: Literal["user", "assistant"]
    text: str
    occurred_at: AwareDatetime
    kind: Literal["foreground", "followup"]
    action_id: Identifier | None = None
    decision_id: Identifier | None = None
    decision_digest: Digest | None = None

    @model_validator(mode="after")
    def validate_provenance(self) -> ConversationUtterance:
        if (self.decision_id is None) != (self.decision_digest is None):
            raise ValueError("decision provenance requires both identity and digest")
        if self.role == "user" and self.decision_id is not None:
            raise ValueError("a user utterance cannot carry a realized decision")
        if self.kind == "followup":
            if (
                self.role != "assistant"
                or self.action_id is None
                or self.decision_id is None
            ):
                raise ValueError("a follow-up requires assistant action provenance")
            if self.event_id != followup_output_id(self.action_id):
                raise ValueError("follow-up output identity disagrees with its action")
        elif self.action_id is not None:
            raise ValueError("an ordinary foreground utterance has no follow-up action")
        return self


class ConversationMessagePage(_WireModel):
    """Read-only page of completed utterances within one continuing life."""

    version: Literal[1] = 1
    life_id: Identifier
    conversation_id: Identifier
    through_sequence: Annotated[int, Field(ge=0)]
    next_sequence: Annotated[int, Field(ge=0)]
    has_more: bool
    messages: Annotated[tuple[ConversationUtterance, ...], Field(max_length=100)]

    @field_validator("version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("conversation message page version must be an integer")
        return value

    @model_validator(mode="after")
    def validate_page(self) -> ConversationMessagePage:
        if self.next_sequence > self.through_sequence:
            raise ValueError("message cursor advances beyond completed snapshot")
        if self.has_more != (self.next_sequence < self.through_sequence):
            raise ValueError("message cursor disagrees with page continuation")
        previous = 0
        seen: set[str] = set()
        for message in self.messages:
            if (message.life_id, message.conversation_id) != (
                self.life_id,
                self.conversation_id,
            ):
                raise ValueError("message belongs to a different conversation or life")
            if not previous < message.sequence <= self.next_sequence:
                raise ValueError("messages must be ordered strictly within the cursor")
            if message.event_id in seen:
                raise ValueError("message event identities must be unique")
            seen.add(message.event_id)
            previous = message.sequence
        return self
