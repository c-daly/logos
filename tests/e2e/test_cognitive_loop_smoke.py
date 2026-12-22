"""Connected cognitive-loop regression and matched association controls.

Run with LOGOS_E2E_CLISTE=1 against an explicitly marked disposable stack.
The tests use the normal Hermes and Apollo APIs. Journal, graph, Redis and
checkpoint reads verify their effects; no test-only ingestion routes are used.
"""

import json
import os
import random
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from cognitive_loop_support import (
    ASSOCIATION_HEADING,
    ConnectedLoop,
    Occurrence,
    Turn,
)

pytestmark = [pytest.mark.e2e, pytest.mark.requires_services]

SEED_TEXT = (
    "Dr. Amelia Thornton is a robotics researcher at Nexus Robotics in Zurich. "
    "She is developing the Chimera manipulator arm for precision assembly tasks."
)
EXPECTED_ENTITIES = {"amelia thornton", "nexus robotics", "zurich"}
QUERY_TEXT = "Tell me about the work happening at Nexus Robotics in Zurich."

ACK = "Reply only with the word OK. Do not repeat any names, places, or claims from my message."
QUESTION = "Which city did I mention with these two people? Reply with only that city name. If you cannot tell, reply UNKNOWN."


@pytest.fixture(scope="module")
def connected_loop():
    if os.getenv("LOGOS_E2E_CLISTE") != "1":
        pytest.skip(
            "requires an explicitly marked connected Cliste qualification stack"
        )
    loop = ConnectedLoop()
    try:
        loop.preflight()
        yield loop
    finally:
        loop.close()


@pytest.fixture(scope="class")
def seed_turn(connected_loop: ConnectedLoop) -> Turn:
    if connected_loop.provider.strip().lower() in {"echo", "mock"}:
        pytest.skip(
            "the optional graph profile requires a provider that can acknowledge without echoing context"
        )
    conversation = f"graph-smoke-{uuid4()}"
    return connected_loop.send(conversation, SEED_TEXT, instruction=ACK, max_tokens=12)


def _resolved_mentions(turn: Turn) -> list[dict]:
    mentions = _graph_result(turn)["resolved_mentions"]
    assert isinstance(mentions, list) and all(
        isinstance(mention, dict) for mention in mentions
    )
    return mentions


def _graph_result(turn: Turn) -> dict:
    result = turn.annotations["user"].experience["content"]["graph_result"]
    assert isinstance(result, dict)
    return result


@pytest.fixture(scope="class")
def milvus_connection(connected_loop: ConnectedLoop):
    from pymilvus import connections

    alias = f"cognitive-loop-{uuid4()}"
    connections.connect(
        alias=alias, host=os.environ["MILVUS_HOST"], port=os.environ["MILVUS_PORT"]
    )
    try:
        yield alias
    finally:
        connections.disconnect(alias)


def _embeddings(alias: str, collection_names: list[str], ids: set[str]) -> dict:
    from pymilvus import Collection, utility

    existing = set(utility.list_collections(using=alias))
    found = {}
    for name in existing.intersection(collection_names):
        collection = Collection(name, using=alias)
        collection.load(timeout=30)
        rows = collection.query(
            expr=f"uuid in {json.dumps(sorted(ids))}",
            output_fields=["uuid", "embedding"],
            consistency_level="Strong",
            timeout=30,
        )
        found.update({row["uuid"]: list(row["embedding"]) for row in rows})
    return found


@pytest.fixture(scope="class")
def graph_probe(connected_loop: ConnectedLoop, seed_turn: Turn) -> Turn:
    # Context is a completed prior generation, so the first retrieval probe
    # populates it before the second probe tests provider input. A neutral
    # acknowledgement avoids admitting the entire enriched prompt as a reply.
    return connected_loop.send(
        seed_turn.conversation_id, QUERY_TEXT, instruction=ACK, max_tokens=12
    )


def test_lightweight_echo_delivery(connected_loop: ConnectedLoop):
    """The base profile exercises correlated delivery without optional NLP or model providers."""
    conversation = f"lightweight-smoke-{uuid4()}"
    text = "  checking delivery: café 🦉  "
    first = connected_loop.send(
        conversation, text, provider="echo", require_proposals=False
    )
    second = connected_loop.send(
        conversation, text, provider="echo", require_proposals=False
    )
    separate = connected_loop.send(
        f"lightweight-other-{uuid4()}", text, provider="echo", require_proposals=False
    )
    assert all(turn.reply.startswith("[echo]") for turn in (first, second, separate))
    assert len({first.request_id, second.request_id, separate.request_id}) == 3
    assert (
        second.provider_input.experience["content"]["payload"]["context_generation"]
        == first.generation
    )
    assert (
        separate.provider_input.experience["content"]["payload"]["context_status"]
        == "miss"
    )
    observations = [
        next(
            event for event in turn.events if event.experience["kind"] == "observation"
        )
        for turn in (first, second, separate)
    ]
    assert len({event.experience["event_id"] for event in observations}) == 3
    assert len({event.receipt["whole_digest"] for event in observations}) == 3
    assert len({event.receipt["time_digest"] for event in observations}) == 3
    assert all(
        event.experience["content"]["payload"]["text"] == text for event in observations
    )


def test_lightweight_rapid_turn_delivery(
    connected_loop: ConnectedLoop, record_property
):
    """Observe both real requests after submitting them without a context wait."""
    conversation = f"rapid-smoke-{uuid4()}"
    loop = connected_loop
    loop.update()
    first = loop.submit(
        conversation, "first quick message", provider="echo", track_cache=False
    )
    second = loop.submit(
        conversation, "second quick message", provider="echo", track_cache=False
    )
    prior = loop.observe(first, require_proposals=False, allow_superseded=True)
    latest = loop.observe(second, require_proposals=False, allow_superseded=True)
    assert prior.request_id != latest.request_id
    assert prior.generation < latest.generation
    assert latest.observed_generation == latest.generation
    assert loop.cached(conversation)[1] == latest.generation
    assert (
        prior.provider_input.experience["content"]["payload"]["context_status"]
        == "miss"
    )
    prepared = latest.provider_input.experience["content"]["payload"]
    seen = prepared["context_generation"]
    if seen is None:
        assert prepared["context_status"] == "miss" and prepared["context"] == []
    else:
        assert prepared["context_status"] == "hit"
        assert seen in (prior.generation[:-2] + "00", prior.generation[:-2] + "01")
    record_property(
        "rapid_turn_context",
        json.dumps(
            {
                "first_generation": prior.generation,
                "second_generation": latest.generation,
                "second_provider_generation": seen,
                "second_provider_status": prepared["context_status"],
                "first_reply_seconds": prior.reply_seconds,
                "second_reply_seconds": latest.reply_seconds,
            }
        ),
    )


@pytest.mark.skipif(
    os.getenv("LOGOS_E2E_ML") != "1", reason="requires the optional ML profile"
)
class TestCognitiveLoopSmoke:
    """Preserve the original graph, embedding and real-provider smoke checks."""

    def test_01_seed_entities_via_llm(self, seed_turn: Turn):
        assert seed_turn.reply and seed_turn.generation
        assert {event.experience["kind"] for event in seed_turn.events} >= {
            "observation",
            "context",
            "output",
            "proposal",
        }

    def test_02_entities_stored_in_neo4j(
        self, connected_loop: ConnectedLoop, seed_turn: Turn
    ):
        mentions = _resolved_mentions(seed_turn)
        expected = {
            mention["node_uuid"]
            for mention in mentions
            if mention["name"].casefold() in EXPECTED_ENTITIES
        }
        assert expected, f"Seed did not resolve any of {EXPECTED_ENTITIES}"
        rows = connected_loop.rows(
            "MATCH (n:Node) WHERE n.uuid IN $ids AND n.relation IS NULL "
            "RETURN n.uuid AS uuid,n.name AS name,n.type AS type",
            ids=list(expected),
        )
        assert {row["uuid"] for row in rows} == expected
        assert all(
            row["name"].casefold() in EXPECTED_ENTITIES and row["type"] for row in rows
        )

    def test_02b_relations_stored_in_neo4j(
        self, connected_loop: ConnectedLoop, seed_turn: Turn
    ):
        edges = _graph_result(seed_turn)["stored_edge_ids"]
        rows = connected_loop.rows(
            "MATCH (edge:Node)-[:FROM]->(src:Node), (edge)-[:TO]->(tgt:Node) "
            "WHERE edge.uuid IN $ids AND edge.relation IS NOT NULL "
            "RETURN edge.relation AS relation,src.name AS source,tgt.name AS target",
            ids=edges,
        )
        assert any(
            row["source"].casefold() in EXPECTED_ENTITIES
            and row["target"].casefold() in EXPECTED_ENTITIES
            for row in rows
        ), (
            "No committed relation between the expected seed entities",
            rows,
        )

    def test_03_embeddings_stored_in_milvus(
        self, milvus_connection: str, seed_turn: Turn
    ):
        graph = _graph_result(seed_turn)
        ids = {
            mention["node_uuid"]
            for mention in graph["resolved_mentions"]
            if mention["name"].casefold() in EXPECTED_ENTITIES
        }
        assert ids
        found = _embeddings(
            milvus_connection,
            [
                "hcg_entity_embeddings",
                "hcg_concept_embeddings",
                "hcg_state_embeddings",
                "hcg_process_embeddings",
            ],
            ids,
        )
        assert (
            set(found) == ids
        ), f"Missing actual seed entity embeddings: {ids - set(found)}"

    def test_03b_edge_embeddings_in_milvus(
        self, milvus_connection: str, seed_turn: Turn
    ):
        from pymilvus import utility

        name = "hcg_edge_embeddings"
        assert name in utility.list_collections(
            using=milvus_connection
        ), f"Edge collection {name!r} was not created"
        ids = set(_graph_result(seed_turn)["stored_edge_ids"])
        assert ids and _embeddings(
            milvus_connection, [name], ids
        ), "No embedding for an actual seed relation"

    def test_04_context_annotation_on_retrieval(
        self, connected_loop: ConnectedLoop, graph_probe: Turn
    ):
        turn = connected_loop.send(
            graph_probe.conversation_id, QUERY_TEXT, instruction=ACK, max_tokens=12
        )
        actual = turn.provider_input.experience["content"]["payload"]
        message = actual["context_message"]
        assert actual["provider_request_prepared"] is True
        assert actual["context_generation"] == graph_probe.generation
        assert actual["context"] == graph_probe.context
        assert message["role"] == "system"
        assert "Relevant knowledge from memory:" in message["content"]
        assert any(name in message["content"].casefold() for name in EXPECTED_ENTITIES)
        assert actual["messages"].count(message) == 1

    def test_05_provider_response_uses_context(
        self, connected_loop: ConnectedLoop, graph_probe: Turn, record_property
    ):
        turn = connected_loop.send(
            graph_probe.conversation_id,
            "Based on what you know, who works at Nexus Robotics and what are they building? Be specific.",
            max_tokens=80,
        )
        actual = turn.provider_input.experience["content"]["payload"]
        assert actual["provider_request_prepared"] is True
        assert actual["context_message"] is not None
        assert actual["messages"].count(actual["context_message"]) == 1
        assert any(
            name in actual["context_message"]["content"].casefold()
            for name in EXPECTED_ENTITIES
        )
        record_property("provider_reply", turn.reply)
        hidden_mention = any(
            name.lower() in turn.reply.lower()
            for name in ("Amelia Thornton", "Chimera")
        )
        record_property("provider_mentions_hidden_target", hidden_mention)
        # The provider's interpretation is observational evidence. The graph
        # and message checks above establish the operational delivery.
        print(f"Provider response: {turn.reply}")


def _post_proposal(loop: ConnectedLoop, payload: dict) -> dict:
    response = httpx.post(
        f"{loop.sophia}/ingest/hermes_proposal",
        json=payload,
        timeout=120,
        trust_env=False,
    )
    assert response.status_code == 201, (response.status_code, response.text)
    result = response.json()
    assert isinstance(result, dict)
    assert (
        result["proposal_id"] == payload["proposal_id"]
        and result["status"] == "accepted"
    )
    loop.update()
    return result


@pytest.fixture(scope="class")
def synthetic_proposal(connected_loop: ConnectedLoop) -> tuple[dict, dict]:
    case_id = uuid4().hex
    dimension = int(os.getenv("LOGOS_EMBEDDING_DIM", "384"))
    rng = random.Random(case_id)
    # The original near-zero fixture used a distance below Sophia's entity
    # match threshold, merging the two intended nodes. Opposing nonzero
    # synthetic vectors keep their distance well above that threshold.
    first = [rng.uniform(2.0, 4.0) * rng.choice((-1, 1)) for _ in range(dimension)]
    second = [-value for value in first]
    first_name = f"Prometheus Laboratory {case_id}"
    second_name = f"Athena Research Group {case_id}"
    model = "synthetic-test-vector"

    def node(name: str, node_type: str, vector: list[float]) -> dict:
        return {
            "name": name,
            "type": node_type,
            "embedding": vector,
            "embedding_id": uuid4().hex,
            "dimension": dimension,
            "model": model,
            "properties": {},
        }

    proposal = {
        "proposal_id": f"direct-proposal-{case_id}",
        "correlation_id": f"direct-request-{case_id}",
        "source_service": "hermes",
        "llm_provider": "test",
        "model": "test",
        "generated_at": datetime.now(UTC).isoformat(),
        "confidence": 0.9,
        "raw_text": f"{first_name} collaborates with {second_name}.",
        "proposed_nodes": [
            node(first_name, "location", first),
            node(second_name, "agent", second),
        ],
        "proposed_edges": [
            {
                "source_name": first_name,
                "target_name": second_name,
                "relation": "COLLABORATES_WITH",
                "confidence": 0.8,
                "bidirectional": True,
                "embedding": first,
                "model": model,
                "properties": {"raw_phrase": "collaborates with"},
            }
        ],
        "document_embedding": {
            "embedding": first,
            "embedding_id": uuid4().hex,
            "dimension": dimension,
            "model": model,
        },
        "metadata": {"test": True, "conversation_id": f"direct-conversation-{case_id}"},
    }
    result = _post_proposal(connected_loop, proposal)
    return proposal, result


@pytest.mark.skipif(
    os.getenv("SOPHIA_ENABLE_DEV_ENDPOINTS") != "1",
    reason="requires explicit local test ingestion endpoint mode",
)
class TestDirectSophiaProposal:
    """Real Sophia ingestion, graph/edge writes, vector storage and idempotence without ML."""

    def test_01_submit_synthetic_proposal(
        self, connected_loop: ConnectedLoop, synthetic_proposal
    ):
        proposal, result = synthetic_proposal
        assert len(set(result["stored_node_ids"])) == 2
        assert len(result["stored_edge_ids"]) == 1
        [original] = [
            event
            for event in connected_loop.events.values()
            if event.experience["event_id"] == proposal["proposal_id"]
        ]
        assert (
            original.experience["content"]["payload"]["raw_text"]
            == proposal["raw_text"]
        )
        sequence = connected_loop.sequence
        replayed = _post_proposal(connected_loop, proposal)
        # The response model assigns its own creation timestamp on every
        # HTTP response. The durable admission identity must remain exact.
        assert {
            key: value for key, value in replayed.items() if key != "created_at"
        } == {key: value for key, value in result.items() if key != "created_at"}
        assert datetime.fromisoformat(replayed["created_at"]) >= datetime.fromisoformat(
            result["created_at"]
        )
        assert connected_loop.sequence == sequence
        assert connected_loop.events[original.sequence].receipt == original.receipt
        names = [node["name"] for node in proposal["proposed_nodes"]]
        nodes = connected_loop.rows(
            "MATCH (n:Node) WHERE n.name IN $names AND n.relation IS NULL RETURN n.uuid AS uuid",
            names=names,
        )
        assert len(nodes) == 2 and {node["uuid"] for node in nodes} == set(
            result["stored_node_ids"]
        )
        edges = connected_loop.rows(
            "MATCH (edge:Node)-[:FROM]->(src:Node), (edge)-[:TO]->(tgt:Node) "
            "WHERE src.name=$source AND tgt.name=$target AND edge.relation=$relation "
            "RETURN edge.uuid AS uuid",
            source=names[0],
            target=names[1],
            relation="COLLABORATES_WITH",
        )
        assert edges == [{"uuid": result["stored_edge_ids"][0]}]

    def test_02_synthetic_nodes_in_neo4j(
        self, connected_loop: ConnectedLoop, synthetic_proposal, milvus_connection: str
    ):
        proposal, result = synthetic_proposal
        ids = set(result["stored_node_ids"])
        actual = connected_loop.rows(
            "MATCH (n:Node) WHERE n.uuid IN $ids RETURN n.uuid AS uuid,n.name AS name,n.type AS type",
            ids=list(ids),
        )
        expected = {
            node["name"]: node["embedding"] for node in proposal["proposed_nodes"]
        }
        assert {node["name"] for node in actual} == set(expected)
        assert {node["uuid"] for node in actual} == ids and all(
            node["type"] for node in actual
        )
        vectors = _embeddings(milvus_connection, ["hcg_entity_embeddings"], ids)
        assert set(vectors) == ids
        for node in actual:
            assert vectors[node["uuid"]] == pytest.approx(
                expected[node["name"]], abs=1e-6
            )

    def test_02b_synthetic_edge_in_neo4j(
        self, connected_loop: ConnectedLoop, synthetic_proposal, milvus_connection: str
    ):
        proposal, result = synthetic_proposal
        [edge_id] = result["stored_edge_ids"]
        edge = proposal["proposed_edges"][0]
        assert connected_loop.rows(
            "MATCH (edge:Node {uuid:$id})-[:FROM]->(src:Node), (edge)-[:TO]->(tgt:Node) "
            "RETURN edge.relation AS relation,src.name AS source,tgt.name AS target",
            id=edge_id,
        ) == [
            {
                "relation": edge["relation"],
                "source": edge["source_name"],
                "target": edge["target_name"],
            }
        ]
        vectors = _embeddings(milvus_connection, ["hcg_edge_embeddings"], {edge_id})
        assert vectors[edge_id] == pytest.approx(edge["embedding"], abs=1e-6)

    def test_03_context_returned_for_similar_query(
        self, connected_loop: ConnectedLoop, synthetic_proposal
    ):
        proposal, result = synthetic_proposal
        first = proposal["proposed_nodes"][0]
        [original] = connected_loop.rows(
            "MATCH (n:Node) WHERE n.uuid IN $ids AND n.name=$name RETURN n.uuid AS uuid",
            ids=result["stored_node_ids"],
            name=first["name"],
        )
        repeated = {
            **proposal,
            "proposal_id": f"direct-dedup-{uuid4()}",
            "correlation_id": f"dedup-request-{uuid4()}",
            "generated_at": datetime.now(UTC).isoformat(),
            "raw_text": f"Research at {first['name']} continues.",
            "proposed_nodes": [first],
            "proposed_edges": [],
        }
        dedup = _post_proposal(connected_loop, repeated)
        assert dedup["stored_node_ids"] == [] and dedup["stored_edge_ids"] == []
        assert any(
            item.get("node_uuid") == original["uuid"]
            for item in dedup["relevant_context"]
        )


def _lookup_control(
    loop: ConnectedLoop, turn: Turn
) -> tuple[str, str | None, set[str]]:
    """Direct set lookup over the same admitted prior roles and exact bindings."""
    current = turn.annotations["user"].experience["content"]
    required = {ref["binding_id"] for ref in current["bindings"]}
    if not current["bindings_complete"]:
        return "unavailable", None, set()
    if not required:
        return "no_cue", None, set()
    extras = set()
    eligible = set()
    incomplete = False
    for prior in loop.events.values():
        event = prior.experience
        if (
            prior.sequence >= turn.proposals["user"].sequence
            or event["conversation_id"] != turn.conversation_id
            or event["request_id"] == turn.request_id
            or event["role"] != "graph_bound_annotation"
        ):
            continue
        annotation = event["content"]
        members = {ref["binding_id"] for ref in annotation["bindings"]}
        if required <= members:
            eligible.add(event["event_id"])
            extras.update(members - required)
            incomplete |= not annotation["bindings_complete"]
    if incomplete or len(extras) > 1:
        return "ambiguous", None, eligible
    return (
        ("accepted", next(iter(extras)), eligible)
        if extras
        else ("miss", None, eligible)
    )


def _hcg_only_control(turn: Turn) -> dict:
    """Use the identical prepared provider input with just the association block removed."""
    actual = turn.provider_input.experience["content"]["payload"]
    context = actual["context_message"]
    if not context or ASSOCIATION_HEADING not in context["content"]:
        return {"removed_association": False, "reply": turn.reply}
    endpoint = os.getenv("LOGOS_E2E_PROVIDER_URL")
    if not endpoint:
        return {
            "removed_association": True,
            "status": "provider control endpoint not configured",
        }
    graph_only = context["content"].split(ASSOCIATION_HEADING, 1)[0].rstrip()
    messages = []
    for message in actual["messages"]:
        if message == context:
            if graph_only:
                messages.append({**message, "content": graph_only})
        else:
            messages.append(message)
    headers = {}
    if key := os.getenv("LOGOS_E2E_PROVIDER_API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    payload = {key: actual[key] for key in ("model", "temperature", "max_tokens")}
    response = httpx.post(
        endpoint,
        headers=headers,
        json={**payload, "messages": messages},
        timeout=120,
        trust_env=False,
    )
    response.raise_for_status()
    return {
        "removed_association": True,
        "reply": response.json()["choices"][0]["message"]["content"],
    }


def _reply_outcome(reply: str, expected: str | None) -> str:
    normalized = reply.strip().casefold().rstrip(".!?")
    if normalized == "unknown":
        return "abstained"
    if expected is None:
        return "response_without_association"
    return "expected_answer" if normalized == expected.casefold() else "other_response"


def _report_case(
    case: int | str,
    expected: str | None,
    query: Turn,
    followup: Turn,
    source: Occurrence | None,
) -> dict:
    control = _hcg_only_control(followup)
    if "reply" in control:
        control["outcome"] = _reply_outcome(control["reply"], expected)
    result = query.queries["user"].experience["content"]
    return {
        "case": case,
        "expected": expected,
        "selected": result["associated"]["name"] if result["associated"] else None,
        "matched": result["matched_count"],
        "eligible": len(result["evidence"]),
        "source_event_id": source.experience["event_id"] if source else None,
        "source_whole_digest": source.receipt["whole_digest"] if source else None,
        "reply": followup.reply,
        "reply_outcome": _reply_outcome(followup.reply, expected),
        "hcg_only": control,
        "delivery_seconds": query.delivery_seconds,
        "reply_seconds": followup.reply_seconds,
    }


def _check_query(
    loop: ConnectedLoop, turn: Turn, expected: str | None
) -> Occurrence | None:
    result = turn.queries["user"].experience["content"]
    lookup_status, lookup_binding, eligible = _lookup_control(loop, turn)
    assert result["status"] == lookup_status == ("accepted" if expected else "miss")
    associated = result["associated"]
    assert (associated and associated["binding_id"]) == lookup_binding
    assert {item["event_id"] for item in result["evidence"]} == eligible
    if expected is None:
        assert associated is None and not turn.associations
        return None
    assert associated["name"].casefold() == expected.casefold()
    supporting = sum(
        any(
            ref["binding_id"] == lookup_binding
            for ref in event.experience["content"]["bindings"]
        )
        for event in loop.events.values()
        if event.experience["event_id"] in eligible
    )
    assert result["supporting_count"] == supporting
    [cache_item] = turn.associations
    assert cache_item["node_uuid"] == associated["node_uuid"]
    assert cache_item["association"]["supporting_count"] == supporting
    contribution = result["contribution"]
    [source] = [
        event
        for event in loop.events.values()
        if event.experience["event_id"] == contribution["annotation_event_id"]
    ]
    assert source.sequence < turn.proposals["user"].sequence
    assert source.experience["conversation_id"] == turn.conversation_id
    assert source.experience["request_id"] != turn.request_id
    assert contribution["sequence"] == source.sequence
    assert contribution["whole_digest"] == source.receipt["whole_digest"]
    annotation = source.experience["content"]
    proposal_id = annotation["proposal_event_id"]
    [proposal] = [
        event
        for event in loop.events.values()
        if event.experience["event_id"] == proposal_id
    ]
    original = proposal.experience
    assert original["kind"] == "proposal" and original["role"] == "user"
    assert original["conversation_id"] == source.experience["conversation_id"]
    assert original["request_id"] == source.experience["request_id"]
    assert proposal.sequence < source.sequence
    assert contribution["event_id"] == proposal_id
    assert contribution["source"] == original["source"]
    assert contribution["role"] == original["role"]
    assert datetime.fromisoformat(
        contribution["occurred_at"]
    ) == datetime.fromisoformat(original["occurred_at"])
    material = original["content"]["payload"]
    assert annotation["proposal"] == material
    assert contribution["text"] == material["raw_text"]
    [observation] = [
        event
        for event in loop.events.values()
        if event.experience["event_id"] in original["related_event_ids"]
        and event.experience["kind"] == "observation"
    ]
    assert observation.sequence < proposal.sequence
    assert observation.experience["source"] == original["source"]
    assert observation.experience["role"] == original["role"]
    assert observation.experience["request_id"] == original["request_id"]
    assert observation.experience["conversation_id"] == original["conversation_id"]
    assert observation.experience["content"]["payload"]["text"] == contribution["text"]
    [graph] = [
        event
        for event in loop.events.values()
        if event.experience["event_id"] in source.experience["related_event_ids"]
        and event.experience["role"] == "graph_annotation"
    ]
    assert proposal.sequence < graph.sequence < source.sequence
    assert graph.experience["related_event_ids"] == [proposal_id]
    assert annotation["graph_result"] == graph.experience["content"]["result"]
    resolved = graph.experience["content"]["result"]["resolved_mentions"]
    for mention in resolved:
        assert (
            mention["name"]
            == material["proposed_nodes"][mention["index"]]["name"].strip()
        )
    assert {(ref["node_uuid"], ref["name"]) for ref in annotation["bindings"]} == {
        (mention["node_uuid"], mention["name"]) for mention in resolved
    }
    assert contribution["mentions"] == [
        {"node_uuid": ref["node_uuid"], "name": ref["name"], "type": ref["node_type"]}
        for ref in annotation["bindings"]
    ]
    assert expected in contribution["text"]
    [reference] = [
        item
        for item in result["evidence"]
        if item["event_id"] == source.experience["event_id"]
    ]
    assert reference["sequence"] == source.sequence
    assert reference["proposal_event_id"] == proposal_id
    for key in ("whole_digest", "material_members_digest", "cue_members_digest"):
        assert reference[key] == source.receipt[key]
    assert cache_item["association"]["evidence"] == [contribution]
    return source


def _consume(loop: ConnectedLoop, turn: Turn, expected: str | None) -> Turn:
    followup = loop.send(
        turn.conversation_id,
        turn.text,
        instruction=QUESTION,
        via_apollo=True,
        max_tokens=24,
    )
    assert followup.request_id != turn.request_id
    first_observation = next(
        event for event in turn.events if event.experience["kind"] == "observation"
    )
    repeated = next(
        event for event in followup.events if event.experience["kind"] == "observation"
    )
    assert repeated.experience["event_id"] != first_observation.experience["event_id"]
    assert repeated.receipt["whole_digest"] != first_observation.receipt["whole_digest"]
    assert repeated.receipt["time_digest"] != first_observation.receipt["time_digest"]
    provider_input = followup.provider_input.experience["content"]["payload"]
    assert provider_input["context_generation"] == turn.generation
    assert [item["name"].casefold() for item in followup.consumed_associations] == (
        [expected.casefold()] if expected else []
    )
    if expected:
        prepared = provider_input["context_message"]["content"]
        assert (
            ASSOCIATION_HEADING in prepared
            and expected in prepared.split(ASSOCIATION_HEADING, 1)[1]
        )
        section = prepared.split(ASSOCIATION_HEADING, 1)[1]
        records = [
            json.loads(line) for line in section.splitlines() if line.startswith("{")
        ]
        [published] = followup.consumed_associations
        [rendered] = [
            record
            for record in records
            if record["node_uuid"] == published["node_uuid"]
        ]
        [original] = published["association"]["evidence"]
        [prepared_evidence] = rendered["evidence"]
        for field in (
            "event_id",
            "sequence",
            "occurred_at",
            "source",
            "role",
            "text",
            "mentions",
        ):
            assert prepared_evidence[field] == original[field]
    return followup


@pytest.mark.skipif(
    os.getenv("LOGOS_E2E_ML") != "1", reason="requires the optional ML profile"
)
def test_connected_association_and_independent_conversations(
    connected_loop: ConnectedLoop, tmp_path, record_property
):
    loop = connected_loop
    if loop.provider == "echo":
        pytest.skip(
            "association control uses a real provider for neutral acknowledgements"
        )
    # Freeze the history/cue mapping before any provider calls. The answer is
    # never included in the new user input or its metadata.
    cases = (
        (
            ("Maria, Peter and Madrid.", "Maria, David and Berlin."),
            "Maria and Peter.",
            "Madrid",
        ),
        (
            ("Maria, Peter and Berlin.", "Maria, David and Madrid."),
            "Maria and Peter.",
            "Berlin",
        ),
        ((), "Maria and Peter.", None),
    )
    evidence = []
    repeated_observations = []
    reports = []
    for index, (history, cue, expected) in enumerate(cases):
        conversation = f"association-smoke-{uuid4()}"
        for text in history:
            loop.send(
                conversation, text, instruction=ACK, via_apollo=True, max_tokens=12
            )
        query = loop.send(
            conversation, cue, instruction=ACK, via_apollo=True, max_tokens=12
        )
        source = _check_query(loop, query, expected)
        if source is not None:
            evidence.append(source)
        followup = _consume(loop, query, expected)
        if index == 0:
            repeated_observations = [
                next(
                    event
                    for event in turn.events
                    if event.experience["kind"] == "observation"
                )
                for turn in (query, followup)
            ]
        reports.append(_report_case(index, expected, query, followup, source))
        if index == 0:
            changed = loop.send(
                conversation,
                "Maria and David.",
                instruction=ACK,
                via_apollo=True,
                max_tokens=12,
            )
            changed_source = _check_query(loop, changed, "Berlin")
            assert changed_source is not None and changed_source != source
            evidence.append(changed_source)
            consumed = _consume(loop, changed, "Berlin")
            reports.append(
                _report_case("changed-cue", "Berlin", changed, consumed, changed_source)
            )
    assert len(evidence) == 3
    sequence = loop.verify_checkpoint(
        evidence + repeated_observations, tmp_path / "memory.pt"
    )
    record_property("checkpoint_sequence", sequence)
    record_property("association_cases", json.dumps(reports))
    print(
        f"Checkpoint {sequence}: {len(evidence)} exact supporting occurrences; cases={json.dumps(reports)}"
    )
