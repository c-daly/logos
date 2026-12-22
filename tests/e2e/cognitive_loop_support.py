"""Read-only observations of the connected conversation delivery path."""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar
from uuid import uuid4

import httpx
import pytest
import redis
from neo4j import GraphDatabase

T = TypeVar("T")
PENDING = "sophia:proposals:pending"
PROCESSING = "sophia:proposals:processing"
DEAD = "sophia:proposals:dead-letter"
ASSOCIATION_HEADING = "Recalled prior experiences (shared mention evidence):"


def _verified_parts(manifest: dict, kind: str, parts: list[tuple[int, bytes]]) -> bytes:
    assert [position for position, _ in parts] == list(range(manifest[f"{kind}_parts"]))
    payload = b"".join(data for _, data in parts)
    assert len(payload) == manifest[f"{kind}_size"]
    assert hashlib.sha256(payload).hexdigest() == manifest[f"{kind}_digest"]
    return payload


@dataclass(frozen=True)
class Occurrence:
    sequence: int
    wire: str
    experience: dict[str, Any]
    receipt: dict[str, Any]


@dataclass(frozen=True)
class SubmittedTurn:
    conversation_id: str
    text: str
    request_id: str | None
    reply: str
    before_sequence: int
    previous_context: list[dict] | None
    previous_generation: str | None
    started: float
    reply_seconds: float


@dataclass(frozen=True)
class Turn:
    conversation_id: str
    request_id: str
    text: str
    reply: str
    events: tuple[Occurrence, ...]
    proposals: dict[str, Occurrence]
    annotations: dict[str, Occurrence]
    queries: dict[str, Occurrence]
    provider_input: Occurrence
    context: list[dict]
    generation: str
    observed_generation: str
    reply_seconds: float
    delivery_seconds: float

    @property
    def associations(self) -> list[dict]:
        return [item for item in self.context if item.get("kind") == "association"]

    @property
    def consumed_associations(self) -> list[dict]:
        payload = self.provider_input.experience["content"]["payload"]
        return [
            item for item in payload["context"] if item.get("kind") == "association"
        ]


class ConnectedLoop:
    """Observe real requests, complete journal receipts and published context."""

    def __init__(self) -> None:
        self.life = os.environ["SOPHIA_MEMORY_LIFE_ID"]
        self.database = os.getenv("NEO4J_DATABASE", "neo4j")
        self.hermes = os.environ["HERMES_URL"].rstrip("/")
        self.apollo = os.environ["APOLLO_URL"].rstrip("/")
        self.sophia = os.environ["SOPHIA_URL"].rstrip("/")
        self.provider = os.getenv("LOGOS_E2E_LLM_PROVIDER", "openai")
        self.model = os.getenv("LOGOS_E2E_LLM_MODEL", "gpt-4o-mini")
        self.wait_seconds = float(os.getenv("LOGOS_E2E_WAIT_SECONDS", "180"))
        self.driver = GraphDatabase.driver(
            os.environ["NEO4J_URI"],
            auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
        )
        self.redis = redis.Redis.from_url(
            os.environ["REDIS_URL"], socket_connect_timeout=2, socket_timeout=5
        )
        self.events: dict[int, Occurrence] = {}
        self.sequence = 0

    def preflight(self) -> None:
        marker = os.environ["LOGOS_E2E_STORE_MARKER"]
        assert marker and self.life
        assert self.redis.get("logos:e2e-test-marker") == marker.encode()
        assert self.rows(
            "MATCH (n:LogosE2ETestMarker {id:$marker}) RETURN count(n) AS count",
            marker=marker,
        ) == [{"count": 1}]
        sophia = httpx.get(f"{self.sophia}/health", timeout=15, trust_env=False)
        sophia.raise_for_status()
        dependencies = sophia.json()["dependencies"]
        assert all(
            dependencies[name]["connected"]
            for name in ("neo4j", "milvus", "experiential_memory")
        )
        hermes = httpx.get(f"{self.hermes}/health", timeout=15, trust_env=False)
        hermes.raise_for_status()
        health = hermes.json()
        assert health["dependencies"]["milvus"]["connected"]
        milvus = health["dependencies"]["milvus"]["details"]
        assert milvus["host"] == os.environ["MILVUS_HOST"]
        assert int(milvus["port"]) == int(os.environ["MILVUS_PORT"])
        if os.getenv("LOGOS_E2E_ML") == "1":
            assert health["dependencies"]["llm"]["connected"]
            assert (
                health["capabilities"]["nlp"]
                == health["capabilities"]["embeddings"]
                == "available"
            )
        states = self.rows(
            "MATCH (l:SophiaMemoryLife {life_id:$life}) "
            "RETURN l.completed_sequence AS completed, l.admitted_sequence AS admitted"
        )
        assert len(states) == 1, "Sophia has not claimed the designated disposable life"
        assert states[0]["completed"] == states[0]["admitted"]
        assert self.redis.llen(DEAD) == 0
        assert self.redis.llen(PENDING) == self.redis.llen(PROCESSING) == 0
        self.sequence = states[0]["completed"]

    def close(self) -> None:
        self.redis.close()
        self.driver.close()

    def rows(self, query: str, **parameters: Any) -> list[dict]:
        with self.driver.session(database=self.database) as session:
            return session.run(query, life=self.life, **parameters).data()

    def wait(self, label: str, check: Callable[[], T | None]) -> T:
        deadline = time.monotonic() + self.wait_seconds
        while time.monotonic() < deadline:
            result = check()
            if result is not None:
                return result
            time.sleep(0.5)
        pytest.fail(
            f"{label} timed out at sequence {self.sequence}; "
            f"pending={self.redis.llen(PENDING)}, processing={self.redis.llen(PROCESSING)}, "
            f"dead={self.redis.llen(DEAD)}"
        )

    def update(self) -> None:
        manifests: dict[int, dict] = {}
        chunks: dict[tuple[int, str], list[tuple[int, bytes]]] = defaultdict(list)
        for row in self.rows(
            """MATCH (j:SophiaExperienceJournal {life_id:$life})
            WHERE j.sequence > $after AND j.receipt_digest IS NOT NULL
            MATCH (c:SophiaMemoryChunk {life_id:$life,
                    record_key:'journal:'+toString(j.sequence)})
            RETURN properties(j) AS manifest,c.kind AS kind,c.position AS position,c.data AS data
            ORDER BY j.sequence,c.kind,c.position""",
            after=self.sequence,
        ):
            manifest = row["manifest"]
            sequence = manifest["sequence"]
            manifests[sequence] = manifest
            chunks[sequence, row["kind"]].append((row["position"], bytes(row["data"])))
        for sequence, manifest in sorted(manifests.items()):
            assert sequence == self.sequence + 1, "gap in committed experience journal"
            encoded = json.loads(
                _verified_parts(manifest, "payload", chunks[sequence, "payload"])
            )
            receipt = json.loads(
                _verified_parts(manifest, "receipt", chunks[sequence, "receipt"])
            )
            wire = encoded["experience"]
            event = json.loads(wire)
            assert event["event_id"] == receipt["event_id"] == manifest["event_id"]
            assert event["life_id"] == receipt["life_id"] == self.life
            assert receipt["sequence"] == sequence and receipt["status"] == "committed"
            self.events[sequence] = Occurrence(sequence, wire, event, receipt)
            self.sequence = sequence

    def cached(self, conversation: str) -> tuple[list[dict], str | None]:
        values = self.redis.mget(
            f"sophia:context:{conversation}",
            f"sophia:context-generation:{conversation}",
        )
        assert isinstance(values, list)
        raw, generation = values
        assert (raw is None) == (generation is None), "partial context publication"
        if raw is None:
            return [], None
        assert isinstance(raw, bytes) and isinstance(generation, bytes)
        items = json.loads(raw)
        assert isinstance(items, list) and all(isinstance(item, dict) for item in items)
        return items, generation.decode()

    def submit(
        self,
        conversation: str,
        text: str,
        *,
        instruction: str | None = None,
        provider: str | None = None,
        via_apollo: bool = False,
        max_tokens: int = 40,
        track_cache: bool = True,
    ) -> SubmittedTurn:
        """Submit an actual provider request without waiting for background delivery."""
        if track_cache:
            self.update()
        before = self.sequence
        previous_context, previous_generation = (
            self.cached(conversation) if track_cache else (None, None)
        )
        messages = [{"role": "user", "content": text}]
        if instruction:
            messages.insert(0, {"role": "system", "content": instruction})
        provider = provider or self.provider
        payload = {
            "messages": messages,
            "metadata": {"conversation_id": conversation, "session_id": conversation},
            "provider": provider,
            "model": "echo-stub" if provider == "echo" else self.model,
            "temperature": 0.0,
            "max_tokens": max_tokens,
        }
        started = time.monotonic()
        request_id = None
        if via_apollo:
            with httpx.stream(
                "POST",
                f"{self.apollo}/api/chat/stream",
                json=payload,
                timeout=120,
                trust_env=False,
            ) as response:
                response.raise_for_status()
                events = [
                    json.loads(line[6:])
                    for line in response.iter_lines()
                    if line.startswith("data: ")
                ]
            assert events and events[-1]["type"] == "end", events
            reply = events[-1]["content"]
            assert reply == "".join(
                event["content"] for event in events if event["type"] == "chunk"
            )
        else:
            request_id = str(uuid4())
            response = httpx.post(
                f"{self.hermes}/llm",
                json=payload,
                headers={"X-Request-ID": request_id},
                timeout=120,
                trust_env=False,
            )
            response.raise_for_status()
            assert response.headers["X-Request-ID"] == request_id
            reply = response.json()["choices"][0]["message"]["content"]
        assert reply
        reply_seconds = time.monotonic() - started
        return SubmittedTurn(
            conversation,
            text,
            request_id,
            reply,
            before,
            previous_context,
            previous_generation,
            started,
            reply_seconds,
        )

    def observe(
        self,
        submitted: SubmittedTurn,
        *,
        require_proposals: bool = True,
        allow_superseded: bool = False,
    ) -> Turn:
        """Wait for both actual stage outcomes and the compatible cache publication."""
        conversation = submitted.conversation_id
        text = submitted.text
        reply = submitted.reply

        def complete() -> Turn | None:
            self.update()
            assert self.redis.llen(DEAD) == 0, "a conversation delivery was rejected"
            recent = [
                event
                for seq, event in self.events.items()
                if seq > submitted.before_sequence
                and event.experience["conversation_id"] == conversation
                and (
                    submitted.request_id is None
                    or event.experience["request_id"] == submitted.request_id
                )
            ]
            observations = [
                event for event in recent if event.experience["kind"] == "observation"
            ]
            if not observations:
                return None
            [observation] = observations
            assert observation.experience["content"]["payload"]["text"] == text
            assert (
                observation.experience["source"],
                observation.experience["role"],
            ) == ("hermes", "user")
            request = observation.experience["request_id"]
            if submitted.request_id is not None:
                assert request == submitted.request_id
            turn = tuple(
                event for event in recent if event.experience["request_id"] == request
            )
            proposal_events = [
                event for event in turn if event.experience["kind"] == "proposal"
            ]
            proposals = {event.experience["role"]: event for event in proposal_events}
            extraction_events = [
                event
                for event in turn
                if event.experience["kind"] == "processing_result"
                and event.experience["content"].get("payload", {}).get("stage")
                == "extraction"
            ]
            extraction_results = {
                event.experience["role"]: event for event in extraction_events
            }
            assert len(proposals) == len(proposal_events)
            assert len(extraction_results) == len(extraction_events)
            failed = {
                role: event
                for role, event in extraction_results.items()
                if event.experience["content"]["payload"]["status"] == "failed"
                and event.experience["content"]["generation"] is not None
            }
            if require_proposals and set(proposals) != {"user", "assistant"}:
                return None
            if set(proposals) | set(failed) != {"user", "assistant"}:
                return None
            for role, proposal in proposals.items():
                assert proposal.experience["source"] == "hermes"
                material = proposal.experience["content"]["payload"]
                failures = (
                    material.get("metadata", {}).get("pipeline", {}).get("failures")
                )
                empty = not material.get("proposed_nodes") and not material.get(
                    "proposed_edges"
                )
                if (failures or empty) and role not in extraction_results:
                    return None
            roles = {
                event.experience["event_id"]: role for role, event in proposals.items()
            }
            annotation_roles = {
                event.experience["event_id"]: roles[
                    event.experience["content"]["proposal_event_id"]
                ]
                for event in turn
                if event.experience["role"] == "graph_bound_annotation"
            }
            annotations = {
                annotation_roles[event.experience["event_id"]]: event
                for event in turn
                if event.experience["role"] == "graph_bound_annotation"
            }
            queries = {
                annotation_roles[event.experience["related_event_ids"][0]]: event
                for event in turn
                if event.experience["role"] == "association_query"
            }
            assert len(annotations) == sum(
                event.experience["role"] == "graph_bound_annotation" for event in turn
            )
            assert len(queries) == sum(
                event.experience["role"] == "association_query" for event in turn
            )
            contexts = [
                event for event in turn if event.experience["kind"] == "context"
            ]
            outputs = [event for event in turn if event.experience["kind"] == "output"]
            if (
                set(annotations) != set(queries)
                or set(queries) != set(proposals)
                or not contexts
                or not outputs
            ):
                return None
            context, generation = self.cached(conversation)
            assistant_outcome = proposals.get("assistant") or failed["assistant"]
            assistant_generation = assistant_outcome.experience["content"]["generation"]
            if (
                generation is None
                or generation < assistant_generation
                or (not allow_superseded and generation != assistant_generation)
                or self.redis.llen(PENDING)
                or self.redis.llen(PROCESSING)
            ):
                return None
            [provider_input] = contexts
            [output] = outputs
            assert (output.experience["source"], output.experience["role"]) == (
                "hermes",
                "assistant",
            )
            assert (
                provider_input.experience["source"],
                provider_input.experience["role"],
            ) == ("hermes", "system")
            assert output.experience["content"]["payload"]["text"] == reply
            prepared = provider_input.experience["content"]["payload"]
            assert prepared["provider_request_prepared"] is True
            if submitted.previous_context is not None:
                assert prepared["context"] == submitted.previous_context
                assert prepared["context_generation"] == submitted.previous_generation
                assert prepared["context_status"] == (
                    "hit" if submitted.previous_generation is not None else "miss"
                )
            assert prepared["messages"][-1]["role"] == "user"
            assert prepared["messages"][-1]["content"] == text
            if prepared["context_message"] is not None:
                assert prepared["context_message"] in prepared["messages"]
            graph_events = [
                event
                for event in turn
                if event.experience["role"] == "graph_annotation"
            ]
            assert len(graph_events) == len(proposals)
            graph_by_proposal = {
                event.experience["related_event_ids"][0]: event
                for event in graph_events
            }
            assert set(graph_by_proposal) == set(roles)
            for role, proposal in proposals.items():
                proposal_id = proposal.experience["event_id"]
                graph = graph_by_proposal[proposal_id].experience
                bound = annotations[role].experience
                query = queries[role].experience
                assert graph["source"] == bound["source"] == query["source"] == "sophia"
                assert bound["related_event_ids"] == [proposal_id, graph["event_id"]]
                assert bound["content"]["graph_result"] == graph["content"]["result"]
                assert query["related_event_ids"][0] == bound["event_id"]
            return Turn(
                conversation,
                request,
                text,
                reply,
                turn,
                proposals,
                annotations,
                queries,
                provider_input,
                context if generation == assistant_generation else [],
                assistant_generation,
                generation,
                submitted.reply_seconds,
                time.monotonic() - submitted.started,
            )

        return self.wait(
            "complete conversation delivery and context generation", complete
        )

    def send(
        self,
        conversation: str,
        text: str,
        *,
        instruction: str | None = None,
        provider: str | None = None,
        via_apollo: bool = False,
        max_tokens: int = 40,
        require_proposals: bool = True,
    ) -> Turn:
        submitted = self.submit(
            conversation,
            text,
            instruction=instruction,
            provider=provider,
            via_apollo=via_apollo,
            max_tokens=max_tokens,
        )
        return self.observe(submitted, require_proposals=require_proposals)

    def verify_checkpoint(
        self, occurrences: list[Occurrence], destination: Path
    ) -> int:
        """Decode actual snapshot members first, then compare to the journal oracle."""
        from cliste.codecs.text import read_utf8
        from cliste.core import Memory
        from cliste.core.tensors import content_digest

        target = max(event.sequence for event in occurrences)

        def checkpoint() -> dict | None:
            records = self.rows(
                "MATCH (l:SophiaMemoryLife {life_id:$life}) "
                "MATCH (c:SophiaMemoryCheckpoint {life_id:$life}) "
                "WHERE c.generation=l.checkpoint_generation AND c.sequence >= $target "
                "RETURN properties(c) AS manifest",
                target=target,
            )
            return records[0]["manifest"] if records else None

        manifest = self.wait("checkpoint containing prior evidence", checkpoint)
        # The stack is quiescent after complete turn delivery. Read only the
        # published generation, never create or alter a snapshot in Sophia.
        checksum = hashlib.sha256()
        size = 0
        count = 0
        with (
            self.driver.session(database=self.database) as session,
            destination.open("wb") as output,
        ):
            parts = session.run(
                "MATCH (c:SophiaMemoryChunk {life_id:$life,record_key:$key,kind:'payload'}) "
                "RETURN c.position AS position,c.data AS data ORDER BY c.position",
                life=self.life,
                key="checkpoint:" + manifest["generation"],
            )
            for row in parts:
                assert row["position"] == count
                data = row["data"]
                output.write(data)
                checksum.update(data)
                size += len(data)
                count += 1
        assert size == manifest["payload_size"] and count == manifest["payload_parts"]
        assert checksum.hexdigest() == manifest["payload_digest"]
        memory = Memory.load(destination)
        assert len(memory) == 2 * manifest["sequence"]
        times = memory.times
        for occurrence in occurrences:
            sequence = occurrence.sequence
            outer = memory.whole_at(2 * sequence - 1)
            members = memory.parts(outer)
            material = memory.parts(members[0])
            decoded = read_utf8(material)
            receipt = occurrence.receipt
            assert decoded == occurrence.wire
            assert content_digest(outer) == receipt["whole_digest"]
            assert content_digest(members[0]) == receipt["material_digest"]
            assert content_digest(material) == receipt["material_members_digest"]
            assert content_digest(members[1:]) == receipt["cue_members_digest"]
            assert content_digest(times[2 * sequence - 1]) == receipt["time_digest"]
            if occurrence.experience["role"] == "graph_bound_annotation":
                references = occurrence.experience["content"]["bindings"]
                assert len(references) == len(members) - 1
                for reference, member in zip(references, members[1:], strict=True):
                    [binding] = self.rows(
                        "MATCH (b:SophiaGraphBinding {life_id:$life,binding_id:$binding}) "
                        "RETURN properties(b) AS binding",
                        binding=reference["binding_id"],
                    )
                    stored = binding["binding"]
                    assert json.loads(stored["reference_json"]) == reference
                    assert content_digest(member) == reference["vector_digest"]
                    assert member.detach().cpu().contiguous().numpy().astype(
                        "<c8", copy=False
                    ).tobytes() == bytes(stored["cue"])
                    assert (
                        hashlib.sha256(stored["cue"]).hexdigest()
                        == stored["cue_checksum"]
                    )
                    [node] = self.rows(
                        "MATCH (n:Node {uuid:$uuid}) RETURN n.cliste_bindings AS bindings",
                        uuid=reference["node_uuid"],
                    )
                    assert node["bindings"].startswith("__LOGOS_JSON__:")
                    assert (
                        json.loads(node["bindings"].removeprefix("__LOGOS_JSON__:"))[
                            self.life
                        ]
                        == reference
                    )
        snapshot_sequence = manifest["sequence"]
        assert isinstance(snapshot_sequence, int) and not isinstance(
            snapshot_sequence, bool
        )
        return snapshot_sequence
