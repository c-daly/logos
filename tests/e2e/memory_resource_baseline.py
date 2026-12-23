"""Deterministic fixture and result identities for the CPU memory resource profile.

This module is safe to import without Cliste, Torch, Neo4j, or optional ML code.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import struct
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

WIDTH = 2048
PREFIX_SIZES = (16, 48, 96)
FIXTURE_VERSION = "memory-resource-prefix-1"
PROTOCOL_VERSION = "memory-resource-observation-1"
PROFILE = "ordinary-memory-resource-cpu"
FIXTURE_SEED = 57820261223
FAMILY = "shared-nested-prefix-1"
QUERY_REPETITIONS = 5
VECTOR_BYTES = WIDTH * 8
SHARED_INDEX = max(PREFIX_SIZES)
MISS_INDEX = SHARED_INDEX + 1
POSITIVE_INDEX = 0
PHASES = (
    ("admission", "memory.resource.admission", "live"),
    ("recall-positive-live", "memory.resource.recall", "live-positive"),
    ("recall-miss-live", "memory.resource.recall", "live-miss"),
    ("readback-live", "memory.resource.readback", "live-all"),
    ("checkpoint", "memory.resource.checkpoint", "save"),
    ("restore", "memory.resource.restore", "verified-checkpoint"),
    ("recall-positive-restored", "memory.resource.recall", "restored-positive"),
    ("recall-miss-restored", "memory.resource.recall", "restored-miss"),
    ("readback-restored", "memory.resource.readback", "restored-all"),
)

RUNTIME_PACKAGES = ("cliste-core", "cliste-codecs", "logos-foundry", "torch")


def expected_runtime_versions(identity: dict[str, Any]) -> dict[str, str]:
    """Extract the exact package identities supplied for this run."""
    runtime = identity.get("cpu_runtime")
    installed = runtime.get("installed_metadata") if isinstance(runtime, dict) else None
    if not isinstance(installed, dict) or any(
        not isinstance(installed.get(name), str) or not installed[name]
        for name in RUNTIME_PACKAGES
    ):
        raise ValueError(
            "Run identity must declare the exact installed CPU package versions"
        )
    return {name: installed[name] for name in RUNTIME_PACKAGES}


def verify_runtime_versions(expected: dict[str, str], actual: dict[str, str]) -> None:
    if expected != actual:
        raise RuntimeError(
            f"Installed CPU package versions differ from run identity: {actual!r}"
        )


def stable_id(label: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"logos:{FIXTURE_VERSION}:{label}"))


def make_fixture() -> tuple[dict[str, Any], bytes]:
    """Generate a fixed-width phasor bank independent of outcome and prefix size."""
    generator = random.Random(FIXTURE_SEED)
    bank = bytearray()
    for _ in range(MISS_INDEX + 1):
        for _ in range(WIDTH):
            phase = generator.random() * math.tau
            bank.extend(struct.pack("<ff", math.cos(phase), math.sin(phase)))
    vectors = bytes(bank)
    events = [
        {
            "ordinal": index,
            "event_id": stable_id(f"event:{index:03d}"),
            "request_id": stable_id(f"request:{index:03d}"),
            "content": {
                "ordinal": f"{index:03d}",
                "text": f"Resource fixture observation {index:03d} with two fixed cue members.",
            },
            "cue_indices": [index, SHARED_INDEX],
        }
        for index in range(max(PREFIX_SIZES))
    ]
    return {
        "version": FIXTURE_VERSION,
        "seed": FIXTURE_SEED,
        "width": WIDTH,
        "vector_format": "little-endian complex64 interleaved real/imaginary",
        "vector_bytes": VECTOR_BYTES,
        "vector_count": MISS_INDEX + 1,
        "vector_sha256": hashlib.sha256(vectors).hexdigest(),
        "conversation_id": stable_id("conversation"),
        "occurred_at_base": "2026-12-01T00:00:00+00:00",
        "positive_index": POSITIVE_INDEX,
        "shared_index": SHARED_INDEX,
        "miss_index": MISS_INDEX,
        "prefix_sizes": list(PREFIX_SIZES),
        "events": events,
    }, vectors


def validate_fixture(fixture: dict[str, Any], vectors: bytes) -> None:
    expected, expected_vectors = make_fixture()
    # Reusing a fixture across machines preserves the actual bank. Refuse a
    # different fixture instead of silently treating it as the frozen corpus.
    if fixture != expected or vectors != expected_vectors:
        raise ValueError("fixture differs from the frozen resource prefix")


def life_id(run_id: str, size: int) -> str:
    return f"{run_id}:prefix-{size:03d}"


def case_id(size: int, phase: str) -> str:
    return f"memory.prefix-{size:03d}.{phase}"


def case_expected(size: int, phase: str) -> dict[str, Any]:
    if phase == "admission":
        return {"admitted_count": size, "receipt_sequence_complete": True}
    if phase.startswith("recall-positive"):
        return {"exact_event_count": 1, "matching_event_id": stable_id("event:000")}
    if phase.startswith("recall-miss"):
        return {"exact_event_count": 0}
    if phase.startswith("readback"):
        return {"exact_receipts": size, "exact_material": size, "exact_cues": size}
    if phase == "checkpoint":
        return {"checkpoint_sequence": size, "verified_journal_entries": size}
    if phase == "restore":
        return {
            "restored_sequence": size,
            "checkpoint_sequence": size,
            "journal_suffix_entries": 0,
        }
    raise ValueError(f"unknown resource phase {phase}")


def describe(values: list[float]) -> dict[str, float | int]:
    """Descriptive statistics for actual samples; p95 is nearest-rank."""
    if not values:
        return {"count": 0}
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p95": ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)],
        "max": ordered[-1],
    }


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
