"""Resource fixture and comparison summaries require no optional tensor runtime."""

import pytest

from tests.e2e.memory_resource_baseline import (
    MISS_INDEX,
    PREFIX_SIZES,
    SHARED_INDEX,
    VECTOR_BYTES,
    WIDTH,
    case_expected,
    case_id,
    describe,
    make_fixture,
    validate_fixture,
)
from tests.e2e.run_memory_resource_baseline import summarize_size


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
