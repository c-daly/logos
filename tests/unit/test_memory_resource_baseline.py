"""Resource fixture and comparison summaries require no optional tensor runtime."""

import pytest

from tests.e2e.memory_resource_baseline import (
    MISS_INDEX,
    PREFIX_SIZES,
    QUERY_REPETITIONS,
    SHARED_INDEX,
    VECTOR_BYTES,
    WIDTH,
    case_expected,
    case_id,
    describe,
    expected_runtime_versions,
    make_fixture,
    validate_fixture,
    verify_runtime_versions,
    write_json,
)
from tests.e2e.run_memory_resource_baseline import (
    harness_identity,
    run_completed,
    summarize_size,
)


def test_fixed_cues_and_nested_prefix_fixture():
    fixture, bank = make_fixture()
    validate_fixture(fixture, bank)
    assert fixture["width"] == WIDTH == 2048
    assert len(bank) == (MISS_INDEX + 1) * VECTOR_BYTES
    assert (
        len(
            {
                bank[index : index + VECTOR_BYTES]
                for index in range(0, len(bank), VECTOR_BYTES)
            }
        )
        == MISS_INDEX + 1
    )
    assert tuple(fixture["prefix_sizes"]) == PREFIX_SIZES
    assert all(event["cue_indices"][1] == SHARED_INDEX for event in fixture["events"])
    assert all(MISS_INDEX not in event["cue_indices"] for event in fixture["events"])
    assert (
        fixture["events"][: PREFIX_SIZES[0]]
        == fixture["events"][: PREFIX_SIZES[-1]][: PREFIX_SIZES[0]]
    )
    with pytest.raises(ValueError):
        validate_fixture(fixture, bank[:-1] + bytes([bank[-1] ^ 1]))


def test_descriptive_stats_and_missing_cases(tmp_path):
    assert describe([]) == {"count": 0}
    assert describe([3.0, 1.0, 2.0, 4.0]) == {
        "count": 4,
        "min": 1.0,
        "median": 2.5,
        "p95": 4.0,
        "max": 4.0,
    }
    rows = summarize_size(tmp_path, 16)
    assert len(rows) == 9
    assert all(
        row["outcome"] == "unmeasured" and not row["measurements"] for row in rows
    )
    assert rows[0]["case_id"] == case_id(16, "admission")
    assert case_expected(16, "readback-restored")["exact_receipts"] == 16


def test_resource_profile_checks_declared_versions_across_releases():
    versions = {
        "cliste-core": "0.4.0",
        "cliste-codecs": "0.4.0",
        "logos-foundry": "0.7.7",
        "torch": "2.8.0+cpu",
    }
    identity = {"cpu_runtime": {"installed_metadata": versions}}
    expected = expected_runtime_versions(identity)
    verify_runtime_versions(expected, versions)
    with pytest.raises(RuntimeError, match="differ from run identity"):
        verify_runtime_versions(expected, {**versions, "cliste-core": "0.3.0"})
    with pytest.raises(ValueError, match="exact installed CPU package versions"):
        expected_runtime_versions({})


def test_late_restore_failure_preserves_readback_but_prevents_completion(tmp_path):
    size = 16
    root = tmp_path / "prefix-016"
    positive = {
        "exact_event_count": 1,
        "event_ids": ["target"],
        "errors": [],
        "recall_ms": 1.0,
    }
    miss = {"exact_event_count": 0, "event_ids": [], "errors": [], "recall_ms": 2.0}
    readback = {
        "exact_receipts": size,
        "exact_material": size,
        "exact_cues": size,
        "errors": [],
        "recall_ms": 10.0,
    }
    write_json(
        root / "restore.json",
        {
            "status": "integrity_violation",
            "error": "restored owner unexpectedly rewrote checkpoint",
            "restored_sequence": size,
            "recall": {
                "positive": [positive] * QUERY_REPETITIONS,
                "miss": [miss] * QUERY_REPETITIONS,
            },
            "readback": readback,
        },
    )
    restore_exit = {
        "size": size,
        "phase": "restore",
        "exit_code": 1,
        "resource_or_time_limit_stop": False,
    }
    admit_exit = {**restore_exit, "phase": "admit", "exit_code": 0}
    write_json(root / "restore-exit.json", restore_exit)
    rows = summarize_size(tmp_path, size)
    restored = next(
        row for row in rows if row["case_id"] == case_id(size, "readback-restored")
    )
    assert restored["outcome"] == "integrity_violation"
    assert restored["observed"] == readback
    assert {item["id"] for item in restored["evidence"]} == {
        "prefix-016/restore.json",
        "prefix-016/restore-exit.json",
    }
    hypothetical_passes = [{**row, "outcome": "passed"} for row in rows]
    assert not run_completed((size,), [admit_exit, restore_exit], hypothetical_passes)
    clean_exits = [admit_exit, {**restore_exit, "exit_code": 0}]
    assert run_completed((size,), clean_exits, hypothetical_passes)
    assert not run_completed((size,), clean_exits, rows)


def test_harness_identity_captures_controller_and_fixture_hashes():
    identity = harness_identity()
    hashes = identity["harness_source_sha256"]
    assert set(hashes) == {
        "tests/e2e/run_memory_resource_baseline.py",
        "tests/e2e/memory_resource_baseline.py",
    }
    assert all(len(digest) == 64 for digest in hashes.values())
