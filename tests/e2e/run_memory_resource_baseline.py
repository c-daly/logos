"""Standalone Sophia/Cliste CPU resource profile using a marked disposable Neo4j.

Run explicitly with the release runtime on sys.path. Neither import nor CLI
help loads optional ML libraries. A separate process owns each life and restore.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from tests.e2e.memory_resource_baseline import (
    FAMILY,
    FIXTURE_VERSION,
    PHASES,
    PREFIX_SIZES,
    PROFILE,
    PROTOCOL_VERSION,
    QUERY_REPETITIONS,
    RUNTIME_PACKAGES,
    WIDTH,
    case_expected,
    case_id,
    describe,
    expected_runtime_versions,
    file_sha256,
    life_id,
    make_fixture,
    validate_fixture,
    verify_runtime_versions,
    write_json,
)


def clock_ms() -> float:
    return time.perf_counter() * 1000


def mem_available_mib() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    raise RuntimeError("Linux MemAvailable is unavailable")


def rss_bytes() -> int:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("Linux VmRSS is unavailable")


class RssSampler:
    """Sample only this fresh worker process, including its native allocations."""

    def __init__(self, interval: float = 0.05) -> None:
        self.interval = interval
        self.started = clock_ms()
        self.baseline = rss_bytes()
        self.samples: list[dict[str, Any]] = []
        self.stage = "startup"
        self.stop = Event()
        self.lock = Lock()
        self.thread = Thread(target=self._sample_loop, daemon=True)
        self.sample()
        self.thread.start()

    def sample(self) -> None:
        with self.lock:
            self.samples.append(
                {
                    "elapsed_ms": clock_ms() - self.started,
                    "stage": self.stage,
                    "rss_bytes": rss_bytes(),
                }
            )

    def _sample_loop(self) -> None:
        while not self.stop.wait(self.interval):
            self.sample()

    def set_stage(self, name: str) -> None:
        self.sample()
        with self.lock:
            self.stage = name
        self.sample()

    def finish(self) -> dict[str, Any]:
        import resource

        self.stop.set()
        self.thread.join()
        self.sample()
        peaks: dict[str, int] = {}
        for item in self.samples:
            stage = item["stage"]
            peaks[stage] = max(peaks.get(stage, 0), item["rss_bytes"])
        return {
            "scope": "Fresh worker process only; after imports, before driver/owner connection, until final verification. Linux VmRSS; excludes Neo4j, controller, other processes and filesystem cache.",
            "interval_ms": self.interval * 1000,
            "baseline_rss_bytes": self.baseline,
            "sampled_peak_rss_bytes": max(peaks.values()),
            "lifetime_max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            * 1024,
            "stage_peak_rss_bytes": peaks,
            "sample_count": len(self.samples),
            "samples": self.samples,
        }


def verify_marker(driver: Any, database: str, marker: str) -> None:
    with driver.session(database=database) as session:
        count = session.run(
            "MATCH (n:LogosE2ETestMarker {id:$marker}) RETURN count(n) AS count",
            marker=marker,
        ).single(strict=True)["count"]
    if count != 1:
        raise RuntimeError("Refusing an unmarked Neo4j instance")


def open_driver(uri: str, user: str, database: str, marker: str) -> Any:
    from neo4j import GraphDatabase

    parts = urlsplit(uri)
    if (
        parts.scheme != "bolt"
        or parts.hostname not in {"127.0.0.1", "localhost"}
        or parts.port in (None, 7687)
    ):
        raise ValueError(
            "Resource baseline requires a marked, non-default loopback Bolt endpoint"
        )
    driver = GraphDatabase.driver(uri, auth=(user, os.environ["NEO4J_PASSWORD"]))
    try:
        driver.verify_connectivity()
        verify_marker(driver, database, marker)
    except Exception:
        driver.close()
        raise
    return driver


def runtime_identity(expected: dict[str, str]) -> dict[str, Any]:
    import importlib.metadata
    from pathlib import Path

    import cliste.codecs.text
    import cliste.core
    import sophia.cognition.continuing_memory
    import torch
    from sophia.cognition.experience import WIDTH as actual_width

    if (
        actual_width != WIDTH
        or torch.version.cuda is not None
        or torch.version.hip is not None
    ):
        raise RuntimeError(
            "Resource baseline requires fixed-width Sophia and CPU Torch"
        )
    versions = {name: importlib.metadata.version(name) for name in RUNTIME_PACKAGES}
    verify_runtime_versions(expected, versions)
    if torch.__version__ != versions["torch"]:
        raise RuntimeError("Imported Torch differs from its installed package identity")
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(),
        "installed_foundry_version": versions["logos-foundry"],
        "installed_metadata": versions,
        "sophia_memory_file": str(
            Path(sophia.cognition.continuing_memory.__file__).resolve()
        ),
        "sophia_memory_sha256": file_sha256(
            Path(sophia.cognition.continuing_memory.__file__)
        ),
        "cliste_core_file": str(Path(cliste.core.__file__).resolve()),
        "cliste_codecs_file": str(Path(cliste.codecs.text.__file__).resolve()),
        "cliste_versions": {
            name: versions[name] for name in ("cliste-core", "cliste-codecs")
        },
    }


def build_experiences(
    fixture: dict, bank: bytes, run: str, size: int
) -> tuple[Any, list[Any], list[Any]]:
    import torch
    from sophia.cognition.experience import (
        Experience,
        ExperienceKind,
        canonical_json,
        vector_rows,
    )

    vectors = vector_rows(bank)
    start = datetime.fromisoformat(fixture["occurred_at_base"])
    experiences, cues = [], []
    for row in fixture["events"][:size]:
        experience = Experience(
            life_id=life_id(run, size),
            event_id=row["event_id"],
            request_id=row["request_id"],
            conversation_id=fixture["conversation_id"],
            kind=ExperienceKind.OBSERVATION,
            source="resource-fixture",
            role="user",
            occurred_at=start + timedelta(seconds=row["ordinal"]),
            content_json=canonical_json(row["content"]),
        )
        experiences.append(experience)
        cues.append(torch.stack([vectors[index] for index in row["cue_indices"]]))
    return vectors, experiences, cues


def instrumented_owner(
    driver: Any, database: str, life: str, interval: int
) -> tuple[Any, Any, Any, Any, float]:
    from sophia.cognition.continuing_memory import ContinuingMemory
    from sophia.cognition.experience import ExperienceDecoder, ExperienceEncoder
    from sophia.cognition.experience_service import ExperienceCoordinator
    from sophia.cognition.experience_store import Neo4jExperienceStore

    @dataclass(frozen=True)
    class TimedEncoder(ExperienceEncoder):
        samples: list[dict[str, Any]] = field(
            default_factory=list, init=False, compare=False
        )

        def encode(self, experience, cues=None):
            start = clock_ms()
            encoded = super().encode(experience, cues)
            self.samples.append(
                {
                    "event_id": experience.event_id,
                    "encode_ms": clock_ms() - start,
                    "material_bytes": len(encoded.material),
                    "cue_bytes": len(encoded.cues),
                }
            )
            return encoded

    class TimedStore(Neo4jExperienceStore):
        def __init__(self):
            super().__init__(driver, database)
            self.appends = []
            self.completes = []
            self.checkpoints = []
            self.loads = []

        def append(self, life_id, writer_id, event_id, payload):
            start = clock_ms()
            entry = super().append(life_id, writer_id, event_id, payload)
            self.appends.append(
                {
                    "event_id": event_id,
                    "append_ms": clock_ms() - start,
                    "journal_payload_bytes": len(payload),
                }
            )
            return entry

        def complete(self, life_id, writer_id, sequence, receipt):
            start = clock_ms()
            result = super().complete(life_id, writer_id, sequence, receipt)
            self.completes.append(
                {
                    "sequence": sequence,
                    "complete_ms": clock_ms() - start,
                    "receipt_bytes": len(receipt),
                }
            )
            return result

        def checkpoint(self, life_id, writer_id, checkpoint):
            start = clock_ms()
            result = super().checkpoint(life_id, writer_id, checkpoint)
            self.checkpoints.append(
                {
                    "sequence": checkpoint.sequence,
                    "publish_ms": clock_ms() - start,
                    "payload_bytes": len(checkpoint.payload),
                    "sha256": hashlib.sha256(checkpoint.payload).hexdigest(),
                }
            )
            return result

        def load(self, life_id, writer_id, *, previous=False, genesis=False):
            start = clock_ms()
            result = super().load(
                life_id, writer_id, previous=previous, genesis=genesis
            )
            self.loads.append(
                {
                    "load_ms": clock_ms() - start,
                    "checkpoint_sequence": (
                        result.checkpoint.sequence if result.checkpoint else 0
                    ),
                    "checkpoint_bytes": (
                        len(result.checkpoint.payload) if result.checkpoint else 0
                    ),
                    "suffix_entries": len(result.entries),
                    "covered_receipts": len(result.receipts),
                    "recovered": result.recovered,
                    "previous": previous,
                    "genesis": genesis,
                }
            )
            return result

    encoder = TimedEncoder()
    store = TimedStore()
    start = clock_ms()
    owner = ContinuingMemory(store, life, checkpoint_interval=interval)
    elapsed = clock_ms() - start
    return (
        owner,
        ExperienceCoordinator(owner, encoder, ExperienceDecoder()),
        encoder,
        store,
        elapsed,
    )


def verify_decoded(
    decoded: Any, expected: dict[str, tuple[Any, Any, Any]]
) -> dict[str, Any]:
    from sophia.cognition.experience import vector_bytes

    events = [match.experience.event_id for match in decoded]
    unique = set(events)
    expected_ids = set(expected)
    errors = []
    if len(events) != len(unique):
        errors.append("duplicate occurrence identity")
    if unique != expected_ids:
        errors.append(f"expected {sorted(expected_ids)}, received {sorted(unique)}")
    exact_receipts = exact_material = exact_cues = 0
    for match in decoded:
        item = expected.get(match.experience.event_id)
        if item is None:
            continue
        experience, cues, receipt = item
        if match.receipt == receipt:
            exact_receipts += 1
        else:
            errors.append(f"receipt mismatch {experience.event_id}")
        if match.experience == experience:
            exact_material += 1
        else:
            errors.append(f"material mismatch {experience.event_id}")
        if vector_bytes(match.cues) == vector_bytes(cues):
            exact_cues += 1
        else:
            errors.append(f"cue mismatch {experience.event_id}")
    return {
        "exact_event_count": len(events),
        "exact_receipts": exact_receipts,
        "exact_material": exact_material,
        "exact_cues": exact_cues,
        "event_ids": events,
        "errors": errors,
    }


def observe_recall(
    coordinator: Any, vectors: Any, fixture: dict, expected: dict
) -> dict:
    # Predetermined alternating order. "First use" means first query of the
    # cue on this owner; miss first use follows the positive query. No OS or DB
    # cache flush, nor claim of an independently cold hardware cache.
    result: dict[str, list[dict]] = {"positive": [], "miss": []}
    target_id = fixture["events"][fixture["positive_index"]]["event_id"]
    positive = {target_id: expected[target_id]}
    for repeat in range(QUERY_REPETITIONS):
        for label, index, oracle in [
            ("positive", fixture["positive_index"], positive),
            ("miss", fixture["miss_index"], {}),
        ]:
            cue = vectors[index : index + 1]
            start = clock_ms()
            decoded = coordinator.recall(cue)
            elapsed = clock_ms() - start
            result[label].append(
                {
                    "repeat": repeat,
                    "recall_ms": elapsed,
                    **verify_decoded(decoded, oracle),
                }
            )
    return result


def observe_all(coordinator: Any, vectors: Any, fixture: dict, expected: dict) -> dict:
    shared = fixture["shared_index"]
    start = clock_ms()
    decoded = coordinator.recall(vectors[shared : shared + 1])
    elapsed = clock_ms() - start
    return {"recall_ms": elapsed, **verify_decoded(decoded, expected)}


def verified_chunks(
    session: Any, life: str, record_key: str, kind: str, manifest: dict, retain: bool
) -> bytes | None:
    digest = hashlib.sha256()
    chunks, total = 0, 0
    material = bytearray() if retain else None
    rows = session.run(
        "MATCH (c:SophiaMemoryChunk {life_id:$life,record_key:$key,kind:$kind}) RETURN c.position AS position,c.data AS data ORDER BY c.position",
        life=life,
        key=record_key,
        kind=kind,
    )
    for row in rows:
        if row["position"] != chunks:
            raise AssertionError("nonconsecutive stored chunks")
        data = bytes(row["data"])
        chunks += 1
        total += len(data)
        digest.update(data)
        if material is not None:
            material.extend(data)
    if (chunks, total, digest.hexdigest()) != (
        manifest[f"{kind}_parts"],
        manifest[f"{kind}_size"],
        manifest[f"{kind}_digest"],
    ):
        raise AssertionError(f"stored {kind} manifest disagreement")
    return bytes(material) if material is not None else None


def verify_storage(
    driver: Any, database: str, life: str, expected: dict, checkpoint: dict
) -> dict:
    """Read real Neo4j manifests/chunks after owner release and independently hash them."""
    from sophia.cognition.experience import (
        AdmissionReceipt,
        EncodedExperience,
        vector_bytes,
        vector_rows,
    )
    from sophia.cognition.tensors import content_digest

    with driver.session(database=database) as session:
        life_row = session.run(
            "MATCH (l:SophiaMemoryLife {life_id:$life}) RETURN properties(l) AS life",
            life=life,
        ).single(strict=True)["life"]
        size = len(expected)
        if (
            life_row["admitted_sequence"] != size
            or life_row["completed_sequence"] != size
        ):
            raise AssertionError("journal watermarks disagree with admissions")
        generation = life_row["checkpoint_generation"]
        manifest = session.run(
            "MATCH(c:SophiaMemoryCheckpoint {life_id:$life,generation:$generation}) RETURN properties(c) AS manifest",
            life=life,
            generation=generation,
        ).single(strict=True)["manifest"]
        if (
            manifest["sequence"] != size
            or manifest["payload_size"] != checkpoint["payload_bytes"]
            or manifest["payload_digest"] != checkpoint["sha256"]
        ):
            raise AssertionError(
                "published checkpoint manifest differs from the actual saved bytes"
            )
        verified_chunks(
            session, life, f"checkpoint:{generation}", "payload", manifest, retain=False
        )
        manifests = [
            row["manifest"]
            for row in session.run(
                "MATCH(j:SophiaExperienceJournal {life_id:$life}) RETURN properties(j) AS manifest ORDER BY j.sequence",
                life=life,
            )
        ]
        if len(manifests) != size:
            raise AssertionError("unexpected number of journal entries")
        records = []
        for ordinal, item in enumerate(manifests, 1):
            if item["sequence"] != ordinal:
                raise AssertionError("nonconsecutive journal sequences")
            raw = verified_chunks(
                session, life, f"journal:{ordinal}", "payload", item, retain=True
            )
            receipt_raw = verified_chunks(
                session, life, f"journal:{ordinal}", "receipt", item, retain=True
            )
            encoded = EncodedExperience.from_bytes(raw)
            receipt = AdmissionReceipt.model_validate_json(receipt_raw)
            original, cues, recorded_receipt = expected[item["event_id"]]
            if (
                encoded.experience != original
                or receipt != recorded_receipt
                or encoded.cues != vector_bytes(cues)
                or content_digest(vector_rows(encoded.material))
                != receipt.material_members_digest
                or content_digest(vector_rows(encoded.cues))
                != receipt.cue_members_digest
            ):
                raise AssertionError(
                    "stored journal content or receipt does not match the admitted fixture"
                )
            records.append(
                {
                    "sequence": ordinal,
                    "event_id": item["event_id"],
                    "payload_bytes": item["payload_size"],
                    "receipt_bytes": item["receipt_size"],
                    "payload_sha256": item["payload_digest"],
                    "receipt_sha256": item["receipt_digest"],
                }
            )
        return {
            "verified_journal_entries": len(records),
            "journal_payload_bytes": sum(row["payload_bytes"] for row in records),
            "journal_receipt_bytes": sum(row["receipt_bytes"] for row in records),
            "checkpoint_sequence": manifest["sequence"],
            "checkpoint_payload_bytes": manifest["payload_size"],
            "checkpoint_parts": manifest["payload_parts"],
            "checkpoint_sha256": manifest["payload_digest"],
            "generation": generation,
            "records": records,
        }


def worker(args: argparse.Namespace) -> int:
    # Optional dependencies are intentionally imported only inside the explicit worker.
    import torch
    from sophia.cognition.experience import AdmissionReceipt

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    fixture = json.loads((args.output / "fixture.json").read_text())
    bank = (args.output / "cues.bin").read_bytes()
    validate_fixture(fixture, bank)
    identity = json.loads((args.output / "identity.json").read_text())
    destination = args.output / f"prefix-{args.size:03d}" / f"{args.phase}.json"
    report: dict[str, Any] = {
        "phase": args.phase,
        "size": args.size,
        "life_id": life_id(args.run_id, args.size),
        "runtime": runtime_identity(expected_runtime_versions(identity)),
        "started_at": datetime.now(UTC).isoformat(),
        "admissions": [],
    }
    sampler = RssSampler()
    driver = owner = None
    exit_code = 0
    try:
        sampler.set_stage("driver_and_fixture")
        driver = open_driver(args.uri, args.user, args.database, args.marker)
        vectors, experiences, cues = build_experiences(
            fixture, bank, args.run_id, args.size
        )
        with driver.session(database=args.database) as session:
            existing = session.run(
                "MATCH (l:SophiaMemoryLife {life_id:$life}) RETURN l.completed_sequence AS sequence",
                life=report["life_id"],
            ).data()
        if args.phase == "admit" and existing:
            raise AssertionError("refusing to reuse an existing life for admission")
        if args.phase == "restore" and existing != [{"sequence": args.size}]:
            raise AssertionError(
                "restoration does not have the expected durable prefix"
            )
        sampler.set_stage("open" if args.phase == "admit" else "restore")
        owner, coordinator, encoder, store, elapsed = instrumented_owner(
            driver, args.database, report["life_id"], max(PREFIX_SIZES) + 1
        )
        report["owner_open_ms"] = elapsed
        report["store_loads"] = store.loads
        if args.phase == "admit":
            sampler.set_stage("admission")
            receipts = []
            for index, (experience, cue) in enumerate(
                zip(experiences, cues, strict=True), 1
            ):
                start = clock_ms()
                receipt = coordinator.admit(experience, cue)
                elapsed = clock_ms() - start
                if receipt.sequence != index or receipt.event_id != experience.event_id:
                    raise AssertionError(
                        "unexpected admission receipt identity or sequence"
                    )
                receipts.append(receipt)
                report["admissions"].append(
                    {
                        "sequence": index,
                        "event_id": experience.event_id,
                        "admission_ms": elapsed,
                        **encoder.samples[-1],
                        **store.appends[-1],
                        **store.completes[-1],
                        "receipt": receipt.model_dump(mode="json"),
                    }
                )
                print("ADMISSION", args.size, index, round(elapsed, 2), flush=True)
            assert (
                not store.checkpoints
            ), "periodic checkpoint contaminated admission measurement"
        else:
            earlier = json.loads((destination.parent / "admit.json").read_text())
            receipts = [
                AdmissionReceipt.model_validate(item["receipt"])
                for item in earlier["admissions"]
            ]
            assert (
                owner.sequence == args.size
                and store.loads[-1]["checkpoint_sequence"] == args.size
                and store.loads[-1]["suffix_entries"] == 0
                and not store.loads[-1]["recovered"]
            )
            report["restored_sequence"] = args.size
        expected = {
            experience.event_id: (experience, cue, receipt)
            for experience, cue, receipt in zip(
                experiences, cues, receipts, strict=True
            )
        }
        sampler.set_stage("recall")
        report["recall"] = observe_recall(coordinator, vectors, fixture, expected)
        sampler.set_stage("readback")
        report["readback"] = observe_all(coordinator, vectors, fixture, expected)
        sampler.set_stage("checkpoint" if args.phase == "admit" else "close_restored")
        start = clock_ms()
        owner.close()
        report["owner_close_ms"] = clock_ms() - start
        owner = None
        report["checkpoints"] = store.checkpoints
        if args.phase == "admit":
            assert len(store.checkpoints) == 1, "one actual final checkpoint expected"
            sampler.set_stage("storage_verification")
            report["storage"] = verify_storage(
                driver, args.database, report["life_id"], expected, store.checkpoints[0]
            )
        else:
            assert (
                not store.checkpoints
            ), "restored unmodified owner unexpectedly rewrote checkpoint"
        report["status"] = "complete"
    except Exception as error:
        report["status"] = (
            "integrity_violation" if isinstance(error, AssertionError) else "error"
        )
        report["error"] = f"{type(error).__name__}: {error}"
        traceback.print_exc()
        exit_code = 1
    finally:
        if owner is not None:
            try:
                sampler.set_stage("failure_cleanup")
                owner.close()
            except Exception as error:
                report["cleanup_error"] = f"{type(error).__name__}: {error}"
        if driver is not None:
            driver.close()
        report["rss"] = sampler.finish()
        report["completed_at"] = datetime.now(UTC).isoformat()
        write_json(destination, report)
    return exit_code


def measurement(name: str, value: float | int | None, unit: str) -> dict | None:
    return None if value is None else {"name": name, "value": value, "unit": unit}


def distribution(prefix: str, samples: list[float], unit: str) -> list[dict]:
    stats = describe(samples)
    if not samples:
        return []
    values = [measurement(prefix + "_samples", stats["count"], "count")]
    for key in ("min", "median", "p95", "max"):
        if key in stats:
            values.append(measurement(prefix + "_" + key, stats[key], unit))
    return [value for value in values if value is not None]


def reference(path: Path, root: Path) -> dict:
    return {
        "kind": "artifact",
        "id": path.relative_to(root).as_posix(),
        "digest": file_sha256(path),
    }


def harness_identity() -> dict[str, Any]:
    """Capture running source hashes, plus Git metadata when in a checkout."""
    runner = Path(__file__).resolve()
    fixture = runner.with_name("memory_resource_baseline.py")
    root = runner.parents[2]
    commit: str | None = None
    dirty: bool | None = None
    try:
        checkout = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if Path(checkout).resolve() == root:
            commit = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip()
            dirty = bool(
                subprocess.check_output(
                    ["git", "status", "--porcelain"], cwd=root
                ).strip()
            )
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    return {
        "harness_commit": commit,
        "harness_dirty": dirty,
        "harness_source_sha256": {
            path.relative_to(root).as_posix(): file_sha256(path)
            for path in (runner, fixture)
        },
    }


def summarize_size(root: Path, size: int) -> list[dict]:
    directory = root / f"prefix-{size:03d}"
    live_path = directory / "admit.json"
    restored_path = directory / "restore.json"
    live = json.loads(live_path.read_text()) if live_path.exists() else {}
    restored = json.loads(restored_path.read_text()) if restored_path.exists() else {}
    rows = []

    def add(
        phase: str,
        report: dict,
        path: Path,
        observed: Any,
        values: list[dict | None],
        valid: bool | None,
        *,
        miss: bool = False,
    ) -> None:
        _, capability, intervention = next(
            entry for entry in PHASES if entry[0] == phase
        )
        exit_path = path.with_name(path.stem + "-exit.json")
        worker_exit = json.loads(exit_path.read_text()) if exit_path.exists() else {}
        if report.get("status") in ("error", "integrity_violation"):
            outcome = report["status"]
            reason = report.get("error")
        elif worker_exit and (
            worker_exit.get("exit_code") != 0
            or worker_exit.get("resource_or_time_limit_stop")
        ):
            outcome = "error"
            reason = f"Worker exited with code {worker_exit.get('exit_code')}."
        elif report.get("status") != "complete" or not worker_exit:
            outcome = "unmeasured"
            reason = "Condition did not complete; inspect the run disposition and worker log."
        elif valid is True:
            outcome = "abstained" if miss else "passed"
            reason = None
        elif valid is False:
            outcome = "failed"
            reason = "Measured outcome disagreed with its fixed fixture or receipt."
        else:
            outcome = "unmeasured"
            reason = "Condition did not complete; inspect the run disposition and worker log."
        evidence = [reference(path, root)] if path.exists() else []
        if exit_path.exists():
            evidence.append(reference(exit_path, root))
        log = path.with_suffix(".log")
        if log.exists():
            evidence.append(reference(log, root))
        rows.append(
            {
                "case_id": case_id(size, phase),
                "family_id": FAMILY,
                "capability_id": capability,
                "intervention": intervention,
                "outcome": outcome,
                "expected": case_expected(size, phase),
                "observed": observed,
                "reason": reason,
                "measurements": [value for value in values if value is not None],
                "evidence": evidence,
            }
        )

    def rss(report: dict, stage: str) -> list[dict | None]:
        samples = report.get("rss", {})
        return [
            measurement(
                "rss_sampled_peak",
                samples.get("stage_peak_rss_bytes", {}).get(stage),
                "bytes",
            ),
            measurement(
                "rss_import_baseline", samples.get("baseline_rss_bytes"), "bytes"
            ),
            measurement(
                "rss_process_sampled_peak",
                samples.get("sampled_peak_rss_bytes"),
                "bytes",
            ),
            measurement(
                "rss_lifetime_max", samples.get("lifetime_max_rss_bytes"), "bytes"
            ),
        ]

    admission = live.get("admissions", [])
    values: list[dict | None] = []
    for metric in ("admission_ms", "encode_ms", "append_ms", "complete_ms"):
        values.extend(
            distribution(
                metric.removesuffix("_ms"), [row[metric] for row in admission], "ms"
            )
        )
    complete = len(admission) == size and [
        row["sequence"] for row in admission
    ] == list(range(1, size + 1))
    add(
        "admission",
        live,
        live_path,
        (
            {"admitted_count": len(admission), "receipt_sequence_complete": complete}
            if live
            else None
        ),
        values + rss(live, "admission"),
        True if complete else None,
    )

    def recall_cases(report: dict, path: Path, suffix: str) -> None:
        for label in ("positive", "miss"):
            samples = report.get("recall", {}).get(label, [])
            first = (
                measurement("first_use_recall", samples[0]["recall_ms"], "ms")
                if samples
                else None
            )
            warm = distribution(
                "warm_recall", [sample["recall_ms"] for sample in samples[1:]], "ms"
            )
            # Store every sample for investigation while keeping each comparison
            # measure (first, warm median, etc.) an unambiguous per-size value.
            good = (
                all(not sample["errors"] for sample in samples)
                if len(samples) == QUERY_REPETITIONS
                else None
            )
            observed = (
                {
                    "repetitions": len(samples),
                    "event_counts": [sample["exact_event_count"] for sample in samples],
                    "matched_event_ids": [sample["event_ids"] for sample in samples],
                    "sample_errors": [sample["errors"] for sample in samples],
                }
                if samples
                else None
            )
            add(
                f"recall-{label}-{suffix}",
                report,
                path,
                observed,
                [first, *warm, *rss(report, "recall")],
                good,
                miss=label == "miss",
            )
        item = report.get("readback")
        add(
            f"readback-{suffix}",
            report,
            path,
            item,
            [
                (
                    measurement("full_coverage_recall", item["recall_ms"], "ms")
                    if item
                    else None
                ),
                *rss(report, "readback"),
            ],
            not item["errors"] if item else None,
        )

    recall_cases(live, live_path, "live")
    storage = live.get("storage")
    checkpoints = live.get("checkpoints", [])
    snapshot = checkpoints[0] if len(checkpoints) == 1 else {}
    add(
        "checkpoint",
        live,
        live_path,
        storage,
        [
            measurement("save_and_close", live.get("owner_close_ms"), "ms"),
            measurement("neo4j_checkpoint_publish", snapshot.get("publish_ms"), "ms"),
            measurement("checkpoint_payload", snapshot.get("payload_bytes"), "bytes"),
            measurement(
                "journal_payload",
                storage.get("journal_payload_bytes") if storage else None,
                "bytes",
            ),
            measurement(
                "journal_receipts",
                storage.get("journal_receipt_bytes") if storage else None,
                "bytes",
            ),
            measurement(
                "checkpoint_chunks",
                storage.get("checkpoint_parts") if storage else None,
                "count",
            ),
            *rss(live, "checkpoint"),
        ],
        True if storage else None,
    )
    loads = restored.get("store_loads", [])
    load = loads[-1] if loads else {}
    add(
        "restore",
        restored,
        restored_path,
        (
            {
                "restored_sequence": restored.get("restored_sequence"),
                "checkpoint_sequence": load.get("checkpoint_sequence"),
                "journal_suffix_entries": load.get("suffix_entries"),
                "covered_receipts": load.get("covered_receipts"),
                "recovered": load.get("recovered"),
            }
            if restored
            else None
        ),
        [
            measurement("restore_owner", restored.get("owner_open_ms"), "ms"),
            measurement("neo4j_checkpoint_load", load.get("load_ms"), "ms"),
            measurement("checkpoint_payload", load.get("checkpoint_bytes"), "bytes"),
            measurement("journal_suffix_entries", load.get("suffix_entries"), "count"),
            *rss(restored, "restore"),
        ],
        True if restored.get("restored_sequence") == size else None,
    )
    recall_cases(restored, restored_path, "restored")
    ordered = {name: index for index, (name, _, _) in enumerate(PHASES)}
    return sorted(rows, key=lambda row: ordered[row["case_id"].split(".", 2)[-1]])


def run_completed(sizes: tuple[int, ...], exits: list[dict], cases: list[dict]) -> bool:
    expected = {(size, phase) for size in sizes for phase in ("admit", "restore")}
    successful = {
        (entry["size"], entry["phase"])
        for entry in exits
        if entry["exit_code"] == 0 and not entry["resource_or_time_limit_stop"]
    }
    return (
        len(exits) == len(expected)
        and successful == expected
        and len(cases) == len(sizes) * len(PHASES)
        and all(row["outcome"] in ("passed", "abstained") for row in cases)
    )


WORKER_BOOT = """
import json,runpy,sys
sys.path[:]=json.loads(sys.argv[1])
sys.argv=['run_memory_resource_baseline',*sys.argv[2:]]
runpy.run_module('tests.e2e.run_memory_resource_baseline',run_name='__main__')
"""


def run_child(args: argparse.Namespace, size: int, phase: str) -> dict:
    directory = args.output / f"prefix-{size:03d}"
    directory.mkdir(exist_ok=True)
    log_path = directory / f"{phase}.log"
    command = [
        sys.executable,
        "-I",
        "-B",
        "-S",
        "-u",
        "-c",
        WORKER_BOOT,
        json.dumps(sys.path),
        "worker",
        "--output",
        str(args.output),
        "--run-id",
        args.run_id,
        "--size",
        str(size),
        "--phase",
        phase,
        "--uri",
        args.uri,
        "--user",
        args.user,
        "--database",
        args.database,
        "--marker",
        args.marker,
    ]
    env = {
        **os.environ,
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "CUDA_VISIBLE_DEVICES": "",
        "PYTHON_DOTENV_DISABLED": "1",
    }
    print("BEGIN", size, phase, "available_mib", mem_available_mib(), flush=True)
    start = clock_ms()
    with log_path.open("xb") as log:
        child = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
        timed_out = False
        try:
            deadline = time.monotonic() + args.worker_timeout
            while child.poll() is None:
                if time.monotonic() >= deadline or mem_available_mib() < 1536:
                    timed_out = True
                    child.terminate()
                    try:
                        child.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                    break
                time.sleep(1)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    result = {
        "size": size,
        "phase": phase,
        "exit_code": child.returncode,
        "resource_or_time_limit_stop": timed_out,
        "worker_wall_ms": clock_ms() - start,
        "available_mib": mem_available_mib(),
    }
    write_json(directory / f"{phase}-exit.json", result)
    print("END", result, flush=True)
    return result


def report_text(baseline: Any) -> str:
    lines = [
        "# Sophia CPU memory resource baseline",
        "",
        f"Run `{baseline.manifest.run_id}` · {baseline.manifest.profile}",
        "",
        "The frozen prefix grows within one related fixture family. Every size uses fresh ownership and process state against the same disposable Neo4j; OS and database caches are not flushed. Exact positive/miss queries use the same cue across sizes. First-use and warm timings are descriptive observations. The echo/language path is outside this profile.",
        "",
        "| Occurrences | Admission median (ms) | Live positive first / warm median (ms) | Live miss warm median (ms) | Restored positive warm median (ms) | Checkpoint (MiB) | Save + close (ms) | Restore (ms) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    by_case = {row.case_id: row for row in baseline.cases}

    def metric(size: int, phase: str, name: str, scale: float = 1) -> str:
        row = by_case[case_id(size, phase)]
        selected = next((item for item in row.measurements if item.name == name), None)
        return "—" if selected is None else f"{selected.value / scale:.3f}"

    for size in baseline.manifest.settings["prefix_sizes"]:
        positive = (
            metric(size, "recall-positive-live", "first_use_recall")
            + " / "
            + metric(size, "recall-positive-live", "warm_recall_median")
        )
        values = [
            str(size),
            metric(size, "admission", "admission_median"),
            positive,
            metric(size, "recall-miss-live", "warm_recall_median"),
            metric(size, "recall-positive-restored", "warm_recall_median"),
            metric(size, "checkpoint", "checkpoint_payload", 1024**2),
            metric(size, "checkpoint", "save_and_close"),
            metric(size, "restore", "restore_owner"),
        ]
        lines.append("| " + " | ".join(values) + " |")
    lines.extend(["", "| Case | Outcome | Observed measurements |", "|---|---|---|"])
    for row in baseline.cases:
        metrics = ", ".join(
            f"{m.name}={m.value:.6g} {m.unit}" for m in row.measurements
        )
        lines.append(
            f'| `{row.case_id}` | {row.outcome} | {metrics or row.reason or "Unmeasured"} |'
        )
    lines.extend(
        [
            "",
            "Raw sampled RSS, individual timings, exact receipt checks and checkpoint/journal manifest validation are available in the referenced per-size artifacts. Logical payload bytes describe retained material and checkpoint serialization; physical database disk usage is unmeasured. No latency or resource pass threshold is asserted.",
            "",
        ]
    )
    return "\n".join(lines)


def run(args: argparse.Namespace) -> int:
    from logos_observability.cognition import BaselineRun

    if not args.output.is_absolute():
        args.output = args.output.resolve()
    if args.output.exists():
        raise FileExistsError("Refusing to rewrite a previous baseline run")
    sizes = tuple(args.sizes)
    if sizes != tuple(sorted(set(sizes))) or any(
        size not in PREFIX_SIZES for size in sizes
    ):
        raise ValueError("Use a sorted distinct subset of the frozen prefix sizes")
    args.run_id = args.run_id or str(uuid4())
    identity = json.loads(args.identity.read_text())
    versions = expected_runtime_versions(identity)
    args.output.mkdir(parents=True)
    write_json(args.output / "identity.json", identity)
    fixture, bank = make_fixture()
    write_json(args.output / "fixture.json", fixture)
    (args.output / "cues.bin").write_bytes(bank)
    started = datetime.now(UTC)
    settings = {
        "corpus_sha256": file_sha256(args.output / "fixture.json"),
        "cue_bank_sha256": file_sha256(args.output / "cues.bin"),
        "prefix_sizes": list(sizes),
        "checkpoint_interval": max(PREFIX_SIZES) + 1,
        "recall_repetitions": QUERY_REPETITIONS,
        "cue_width": WIDTH,
        "cue_members_per_experience": 2,
        "independence": "one related deterministic prefix family across 3 fresh lives; repeated query timings are dependent samples",
        "timing_scope": "wall clock around actual released owner calls, database fencing and decoded results; first-use per cue, no machine/DB cache flushing",
        "rss_scope": "fresh Python worker only, Linux VmRSS samples every 50 ms plus boundary samples and lifetime max RSS; excludes database and controller",
        "storage_scope": "logical serialized payload bytes verified against actual Neo4j manifests and chunks; physical store usage unmeasured",
        "device": "CPU, 1 intra/inter-op thread",
        "runtime_packages": versions,
        "environment": platform.platform(),
        "load_context": args.load_context,
        "start_available_mib": mem_available_mib(),
        "worker_timeout_seconds": args.worker_timeout,
        "identity_provenance": "supplied preparation manifest",
        **harness_identity(),
    }
    write_json(
        args.output / "protocol.json",
        {
            "manifest_start": {
                "run_id": args.run_id,
                "corpus_version": FIXTURE_VERSION,
                "protocol_version": PROTOCOL_VERSION,
                "profile": PROFILE,
                "started_at": started.isoformat(),
                "revisions": identity["revisions"],
                "settings": settings,
            },
            "expected_cases": {
                case_id(size, phase): case_expected(size, phase)
                for size in sizes
                for phase, _, _ in PHASES
            },
        },
    )
    exits = []
    try:
        driver = open_driver(args.uri, args.user, args.database, args.marker)
        driver.close()
        for size in sizes:
            if mem_available_mib() < 7 * 1024:
                print(
                    "Stopping before remaining sizes: available memory below 7 GiB",
                    flush=True,
                )
                break
            first = run_child(args, size, "admit")
            exits.append(first)
            if first["resource_or_time_limit_stop"]:
                break
            if first["exit_code"] != 0:
                continue
            if mem_available_mib() < 7 * 1024:
                break
            restored = run_child(args, size, "restore")
            exits.append(restored)
            if restored["resource_or_time_limit_stop"]:
                break
    finally:
        write_json(args.output / "worker-exits.json", exits)
        cases = [case for size in sizes for case in summarize_size(args.output, size)]
        complete = run_completed(sizes, exits, cases)
        settings["run_status"] = "complete" if complete else "partial_or_failed"
        settings["end_available_mib"] = mem_available_mib()
        artifacts = [
            {
                "id": path.relative_to(args.output).as_posix(),
                "path": path.relative_to(args.output).as_posix(),
                "sha256": file_sha256(path),
                "media_type": (
                    "application/json"
                    if path.suffix == ".json"
                    else (
                        "application/octet-stream"
                        if path.suffix == ".bin"
                        else "text/plain"
                    )
                ),
            }
            for path in sorted(args.output.rglob("*"))
            if path.is_file()
        ]
        baseline = BaselineRun.model_validate(
            {
                "schema_version": 1,
                "manifest": {
                    "run_id": args.run_id,
                    "corpus_version": FIXTURE_VERSION,
                    "protocol_version": PROTOCOL_VERSION,
                    "profile": PROFILE,
                    "started_at": started,
                    "completed_at": datetime.now(UTC),
                    "revisions": identity["revisions"],
                    "artifacts": artifacts,
                    "settings": settings,
                },
                "cases": cases,
            }
        )
        write_json(args.output / "baseline.json", baseline.model_dump(mode="json"))
        (args.output / "report.md").write_text(report_text(baseline))
    return 0 if complete else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "worker"):
        p = sub.add_parser(name)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--run-id", required=name == "worker")
        p.add_argument(
            "--uri", default=os.getenv("NEO4J_URI"), required=not os.getenv("NEO4J_URI")
        )
        p.add_argument("--user", default="neo4j")
        p.add_argument("--database", default="neo4j")
        p.add_argument("--marker", required=True)
        if name == "run":
            p.add_argument(
                "--identity",
                type=Path,
                required=True,
                help="Run identity JSON with revisions and cpu_runtime.installed_metadata for Cliste, Foundry and Torch.",
            )
            p.add_argument("--sizes", type=int, nargs="+", default=list(PREFIX_SIZES))
            p.add_argument("--worker-timeout", type=int, default=600)
            p.add_argument(
                "--load-context",
                required=True,
                help="Record known concurrent workload and resource conditions.",
            )
        else:
            p.add_argument("--size", type=int, choices=PREFIX_SIZES, required=True)
            p.add_argument("--phase", choices=["admit", "restore"], required=True)
    args = parser.parse_args()
    return run(args) if args.command == "run" else worker(args)


if __name__ == "__main__":
    raise SystemExit(main())
