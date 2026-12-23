"""Project immutable recorded baseline evidence into typed inspection pages."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tests.e2e.functional_baseline import artifact_reference, sha256, write_json


def retained_artifact(root: Path, reference: dict) -> Path:
    """Read only a referenced, digest-verified artifact within the run."""
    relative_path = reference["path"]
    if not isinstance(relative_path, str):
        raise ValueError("artifact path must be a string")
    path = (root / relative_path).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("artifact is outside the recorded run")
    if sha256(path) != reference["sha256"]:
        raise ValueError(f"recorded artifact digest changed: {reference['path']}")
    return path


def _receipt(event: dict) -> dict:
    experience, receipt = event["experience"], event["receipt"]
    return {
        "kind": "receipt",
        "experience_kind": experience["kind"],
        "source": experience["source"],
        "role": experience["role"],
        **{
            key: receipt[key]
            for key in (
                "status",
                "codec_version",
                "whole_digest",
                "material_digest",
                "material_members_digest",
                "cue_members_digest",
                "time_digest",
            )
        },
    }


def _ref(kind: str, identifier: str, **fields: Any) -> dict:
    return {"kind": kind, "id": identifier, **fields}


def _correlation(event: dict, run_id: str, case_id: str) -> dict:
    experience = event["experience"]
    return {
        **{
            key: experience[key]
            for key in (
                "life_id",
                "conversation_id",
                "request_id",
                "event_id",
                "occurred_at",
                "produced_at",
                "related_event_ids",
            )
        },
        "sequence": event["sequence"],
        "run_id": run_id,
        "case_id": case_id,
    }


def inspection_records(event: dict, run_id: str, case_id: str) -> list[dict]:
    """Preserve the actual stage detail alongside the receipt for that event."""
    experience, receipt = event["experience"], event["receipt"]
    content = experience["content"]
    correlation = _correlation(event, run_id, case_id)
    identity = experience["event_id"]
    related = [
        _ref("event", reference, life_id=experience["life_id"], relation="related")
        for reference in experience["related_event_ids"]
    ]
    related.append(
        _ref(
            "occurrence",
            identity,
            life_id=experience["life_id"],
            digest=receipt["whole_digest"],
            relation="admitted",
        )
    )
    records = [
        {
            "schema_version": 1,
            "record_id": f"{identity}:receipt",
            "producer": "sophia",
            "correlation": correlation,
            "availability": "available",
            "outcome": receipt["status"],
            "references": list(related),
            "detail": _receipt(event),
        }
    ]
    detail = None
    reason = None
    stage = experience["role"]
    if stage == "graph_annotation":
        result = content["result"]
        detail = {
            "kind": "graph",
            "operation": "proposal_processing",
            "node_ids": result["stored_node_ids"],
            "edge_ids": result["stored_edge_ids"],
            "resolved_mentions": result.get("resolved_mentions", []),
        }
        reason = (
            "candidate resolution timing and prior filter counts were uninstrumented"
        )
    elif stage == "graph_bound_annotation":
        detail = {
            "kind": "binding",
            "status": "complete" if content["bindings_complete"] else "incomplete",
            "bindings": content["bindings"],
            "bindings_complete": content["bindings_complete"],
        }
    elif stage == "association_query":
        # Only expose actual retained fields. The eligible count is the
        # length of the policy's complete recorded evidence.
        detail = {
            "kind": "association",
            **{
                key: content[key]
                for key in (
                    "status",
                    "cues",
                    "associated",
                    "evidence",
                    "matched_count",
                    "supporting_count",
                    "contribution",
                    "reason",
                )
            },
            "eligible_count": len(content["evidence"]),
        }
        reason = "filter breakdown and decision duration were uninstrumented"
        related.extend(
            _ref(
                "occurrence",
                item["event_id"],
                life_id=experience["life_id"],
                digest=item["whole_digest"],
                relation="eligible_support",
            )
            for item in content["evidence"]
        )
    elif experience["kind"] == "context":
        payload = content["payload"]
        graph, associations = [], []
        for item in payload["context"]:
            node_uuid = item.get("node_uuid")
            if not node_uuid:
                continue
            if item.get("kind") == "association":
                associations.append(
                    _ref("graph_node", node_uuid, label=item.get("name"))
                )
                for evidence in item.get("association", {}).get("evidence", []):
                    associations.append(
                        _ref(
                            "occurrence",
                            evidence["annotation_event_id"],
                            life_id=experience["life_id"],
                            digest=evidence["whole_digest"],
                            relation="consumed_evidence",
                        )
                    )
            else:
                graph.append(_ref("graph_node", node_uuid, label=item.get("name")))
        detail = {
            "kind": "context",
            "disposition": (
                "provider_request_prepared"
                if payload["provider_request_prepared"]
                else "provider_request_not_prepared"
            ),
            "generation": payload["context_generation"],
            "status": payload["context_status"],
            "hcg_references": graph,
            "association_references": associations,
            "prepared_input": {
                key: payload[key]
                for key in (
                    "messages",
                    "provider",
                    "model",
                    "temperature",
                    "max_tokens",
                )
                if key in payload
            },
        }
    if detail is not None:
        kind = detail["kind"]
        records.append(
            {
                "schema_version": 1,
                "record_id": f"{identity}:{kind}",
                "producer": experience["source"],
                "correlation": correlation,
                "availability": "partial" if reason else "available",
                "reason": reason,
                "outcome": detail.get("status", content.get("status", "recorded")),
                "references": related,
                "detail": detail,
            }
        )
    return records


def _case_identity(path: Path, families: dict) -> str | None:
    if len(path.parts) != 3 or path.parts[0] != "cases":
        return None
    family, stem = path.parts[1], path.stem
    # Resolve actual case identity against frozen step ids.
    for step in sorted(families.get(family, []), key=len, reverse=True):
        if stem == step or stem in {
            f"{step}-followup",
            f"{step}-error",
            f"{step}-followup-error",
        }:
            return f"{family}.{step}"
    return None


def project(baseline: Path, output: Path) -> tuple[int, int]:
    """Build a separate inspection companion; the original run remains immutable."""
    root = baseline.parent
    document = json.loads(baseline.read_text())
    manifest = document["manifest"]
    run_id = manifest["run_id"]
    artifacts = {item["path"]: item for item in manifest["artifacts"]}
    corpus = json.loads(retained_artifact(root, artifacts["corpus.json"]).read_text())
    families = {
        family["family_id"]: [step["id"] for step in family["steps"]]
        for family in corpus["families"]
    }
    validation = json.loads(
        retained_artifact(root, artifacts["checkpoint-validation.json"]).read_text()
    )
    # A complete checkpoint validation checked all receipts in the final
    # journal. Match exact journal event bytes and receipt fields again before
    # assigning verified retained status to a projected case readback.
    final = None
    if "final-journal.json" in artifacts:
        final = json.loads(
            retained_artifact(root, artifacts["final-journal.json"]).read_text()
        )
    verified = (
        validation["status"] == "verified"
        and final is not None
        and validation["verified_receipts"] == len(final["occurrences"])
        and validation["sequence"] >= final["sequence"]
        and "checkpoint.pt" in artifacts
    )
    if verified:
        retained_artifact(root, artifacts["checkpoint.pt"])
    journal = {
        event["experience"]["event_id"]: event
        for event in (final["occurrences"] if final else [])
    }
    records: dict[str, dict] = {}
    readbacks: dict[str, dict] = {}
    inputs = []
    for path, reference in sorted(artifacts.items()):
        case_id = _case_identity(Path(path), families)
        if not case_id:
            continue
        case = json.loads(retained_artifact(root, reference).read_text())
        events = (
            case.get("actual", {}).get("events")
            or case.get("actual_turn", {}).get("events")
            or case.get("events")
            or case.get("events_since_step", [])
        )
        if not events:
            continue
        inputs.append(reference)
        for event in events:
            event_id = event["experience"]["event_id"]
            for record in inspection_records(event, run_id, case_id):
                key = record["record_id"]
                if key in records and records[key] != record:
                    raise ValueError(f"conflicting observations for {key}")
                records[key] = record
            source = "journal"
            if verified and journal.get(event_id) == event:
                source = "verified_retained"
            readback = {
                "schema_version": 1,
                "record_id": f"{event_id}:receipt",
                "correlation": _correlation(event, run_id, case_id),
                "availability": "available",
                "source": source,
                "receipt": _receipt(event),
                "content": event["experience"],
            }
            if (
                readback["record_id"] in readbacks
                and readbacks[readback["record_id"]] != readback
            ):
                raise ValueError(f"conflicting readback for {event_id}")
            readbacks[readback["record_id"]] = readback
    output.mkdir(parents=True, exist_ok=False)
    page = {
        "schema_version": 1,
        "records": sorted(
            records.values(),
            key=lambda r: (r["correlation"]["sequence"], r["record_id"]),
        ),
        "next_cursor": None,
        "high_watermark": final["sequence"] if final else None,
        "availability": "partial",
        "reason": "Projection of recorded baseline evidence. Uninstrumented stages and counts remain absent.",
    }
    write_json(output / "inspection.json", page)
    write_json(output / "readbacks.json", list(readbacks.values()))
    write_json(
        output / "inspection-provenance.json",
        {
            "schema_version": 1,
            "run_id": run_id,
            "source_baseline_sha256": sha256(baseline),
            "source_cases": inputs,
            "checkpoint_validation": artifacts["checkpoint-validation.json"],
            "checkpoint": artifacts.get("checkpoint.pt"),
            "final_journal": artifacts.get("final-journal.json"),
            "projection_artifacts": [
                artifact_reference(output, output / "inspection.json"),
                artifact_reference(output, output / "readbacks.json"),
            ],
        },
    )
    return len(records), len(readbacks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records, readbacks = project(args.baseline, args.output)
    print(f"{records} inspection records, {readbacks} recorded readbacks")


if __name__ == "__main__":
    main()
