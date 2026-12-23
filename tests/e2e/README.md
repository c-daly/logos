# E2E Test Infrastructure

This directory contains end-to-end test infrastructure for LOGOS.

## Structure

```
tests/e2e/
├── README.md           # This file
├── run_e2e.sh          # Helper script to manage test stack
└── stack/
    ├── logos/          # LOGOS-specific stack (generated)
    │   ├── docker-compose.test.yml
    │   ├── .env.test
    │   └── STACK_VERSION
    └── shared/         # Shared resources (if any)
```

## Quick Start

```bash
# Start the test stack
./tests/e2e/run_e2e.sh up

# Seed test data (load ontology, init Milvus collections)
./tests/e2e/run_e2e.sh seed

# Run tests
./tests/e2e/run_e2e.sh test

# Check status
./tests/e2e/run_e2e.sh status

# Stop the stack
./tests/e2e/run_e2e.sh down

# Full cleanup (including volumes)
./tests/e2e/run_e2e.sh clean
```

## Connected Cognitive Loop

Use the attached mode to exercise an already-running, disposable LOGOS stack. It preserves the supplied service endpoints and does not start, seed or stop services.

```bash
./tests/e2e/run_e2e.sh run tests/e2e/test_cognitive_loop_smoke.py
```

For the Cliste integration, set `LOGOS_E2E_CLISTE=1` and the actual `SOPHIA_URL`, `HERMES_URL`, `APOLLO_URL`, `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `MILVUS_HOST`, `MILVUS_PORT`, `REDIS_URL` and `SOPHIA_MEMORY_LIFE_ID` for the disposable stack. Set `LOGOS_E2E_STORE_MARKER` to the unique value recorded by the qualification fixture on both the Neo4j `LogosE2ETestMarker` node (`id`) and Redis key `logos:e2e-test-marker`. Verify that the stores are the intended isolated test resources before creating those markers. The connected test checks the markers before issuing requests.

The ordinary profile exercises the actual echo provider, correlated experience delivery, rapid turns, and context freshness without optional NLP/model packages. Enable `SOPHIA_ENABLE_DEV_ENDPOINTS=1` on the disposable Sophia service and test environment to include the synthetic direct-proposal graph/vector and retry regression.

Set `LOGOS_E2E_ML=1` only for a separately prepared profile with genuine extraction, embeddings and a configured model. Set `LOGOS_E2E_LLM_PROVIDER` and `LOGOS_E2E_LLM_MODEL`; the paired provider control uses `LOGOS_E2E_PROVIDER_URL` and, where required, `LOGOS_E2E_PROVIDER_API_KEY`. The optional check decodes an actual published Cliste checkpoint, so run with a compatible installed Cliste test interpreter and a checkpoint interval that permits publication during the scenario (for example, 32 experiences). The base profile does not import those optional test libraries. The tests report actual reply outcomes and matched controls separately from structural delivery.

## Functional baseline and comparison

The first behavioral corpus for [Foundry #578](https://github.com/c-daly/logos/issues/578) lives in `functional_baseline_corpus.json`. It contains twelve independent fictional conversation families with sixteen probes: unique and repeated associations, conflicts with unequal support, missing and near-match evidence, reversed cue order, changed cues, swapped conversation histories, a correction, an extra-free result, same-request exclusion and multiple distinct extra members. Each scenario specifies the earlier exposures, query and frozen expected outcome. A correction case records the corrected proposition separately from the current shared-mention policy's expected abstention.

The second corpus, `functional_baseline_held_out_corpus.json`, freezes the independently evaluated `association-held-out-direct-1` reference. It uses 20 new fictional names across four separate history families, 22 direct proposals and 11 probes (five expected selections, six expected abstentions). The additional cases vary cue counts from zero to four, encounter shapes, order, target positions and request/conversation scope. Run it on a fresh isolated ordinary stack using the existing `run` command below with `--corpus tests/e2e/functional_baseline_held_out_corpus.json`. Its file SHA-256 is `3f1baaff972177b40b7a3660b5a73e529ef0231c3b69e60e772e38071fb488ee`. Compare future runs using the same corpus version and digest. The direct association profile controls extraction and measures the realized cue policy and its exact-set, lexical and order/frequency comparators.

Two profile entry points are available.

| Profile | Scope |
| --- | --- |
| `ordinary-controlled` | Direct Sophia development endpoint, synthetic orthogonal embeddings with a frozen role-independent axis assignment, real HCG graph resolution and Cliste admission/association. Each probe has independent set, first/last, frequency and lexical comparators over actual earlier records. This profile controls extraction and supplies no language interpretation result. |
| `optional-connected-model` | Real Hermes/Apollo turns and model extraction with the same corpus where applicable. Observe an acknowledged history, a cue, and the subsequent turn consuming its produced context (a deliberately synchronized protocol). Actual provider messages, context generation and reply are retained. Independently replay combined, HCG-only, association-only and neither context arms through the explicitly configured provider endpoint, preserving other prepared messages and generation settings. Record non-neutral acknowledgments, existing answer exposure and errors. |

The attached runner requires `LOGOS_E2E_CLISTE=1` and both verified disposable-store markers described above. It additionally requires a fresh, quiescent Sophia life with sequence zero, so keep ordinary connected regression tests in a separate trial. It uses the supplied service and store endpoints and never starts, seeds or stops them itself. Use the supported isolated stack selection tools for its lifecycle.

From repository root:

```bash
# Freeze an inspectable corpus copy without driving the services.
poetry run python -m tests.e2e.run_functional_baseline freeze --output /tmp/reference-corpus.json

# Exercise only a fresh, explicitly marked ordinary CPU stack, with
# SOPHIA_ENABLE_DEV_ENDPOINTS=1 configured on both service and test process.
poetry run python -m tests.e2e.run_functional_baseline run \
  --profile ordinary-controlled \
  --corpus /tmp/reference-corpus.json \
  --identity /path/to/verified-preparation.json \
  --output /path/to/new-reference-run

# Select one family for a separate disposable life if needed.
# Add --family swapped (repeatable).

# Pair two recorded results without invoking any services.
poetry run python -m tests.e2e.run_functional_baseline compare \
  --reference /path/to/new-reference-run/baseline.json \
  --candidate /path/to/new-candidate-run/baseline.json \
  --output /path/to/new-comparison.json

# Create an Apollo inspection companion from the immutable run.
poetry run python -m tests.e2e.project_functional_baseline \
  --baseline /path/to/new-reference-run/baseline.json \
  --output /path/to/new-inspection-directory
```

The identity manifest must describe the actual prepared service revisions (a qualification receipt's `service_sources.*.commit` or a `revisions` mapping with logos, sophia, hermes and apollo). It is preserved as supplied evidence. Separately verify real image/package/model identities during preparation. The runner also records its own source digests, commit and working-tree status and the actual test interpreter distributions. Supply the verified ordinary or separately prepared model profile. Explicitly enable `LOGOS_E2E_ML=1`, configure provider/model and set `LOGOS_E2E_PROVIDER_URL` to enable actual provider replays for the optional profile. The runner requires explicit provider/model, never launches an optional model, and marks replay outcomes unmeasured when no endpoint is supplied.

For independent full retained-vector readback, add `--verify-checkpoint` with a compatible CPU Cliste test interpreter and a disposable Sophia checkpoint interval that publishes the final sequence (the direct profile has four journal receipts per proposal, so interval 4 is suitable). Checkpoint verification independently reads the published manifest and chunks, decodes each recorded event and checks exact member/whole/time digests and binding bytes. Keep the final shutdown readback and cleanup evidence from the stack's lifecycle verifier as separate artifacts.

Each output directory has the immutable supplied corpus/identity, starting and completed manifests, `baseline.json` (versioned run and case records), detailed `cases/<family>/<step>.json` with actual events, receipts and prepared inputs, final journal and checkpoint validation records and `report.md`. Outputs are created with exclusive writes. A partially observed case is preserved, and subsequent unmeasured stages remain explicit. Behavioral misses and wrong outcomes are recorded as findings. Unresolved delivery or evidence-integrity failure makes the runner exit nonzero after capturing available artifacts.

The offline projection command produces canonical `InspectionPage` records in `inspection.json` and an array of `InspectionReadback` values in `readbacks.json`, with their source and output digests captured in `inspection-provenance.json`. Keep them beside the unchanged baseline and use their shared run/case/event identifiers in Apollo. The projection describes actual receipts, graph results, binding records, association decisions and prepared context, with uninstrumented metrics absent. Verified retained readback status requires the recorded verified checkpoint and an exact match to the independently decoded journal record. Other retained journal values are identified as journal material.

Count unique scenario families separately from probes, interventions, receipts and provider replays. The initial ordinary corpus is a controlled association/reference qualification; it does not establish general language understanding, learned correction semantics or broad cognitive autonomy. Orthogonal source identities expose the exact-member retrieval policy under known inputs. Different corpus families use disjoint names but this attached profile shares one graph and life. Run families separately in fresh lives to test different isolation scopes. Optional provider evidence consumption is scored independently from association selection and may fail despite accurate retrieval. Existing operational regression tests still evaluate immediate successive turns, actual provider delivery, and service interruptions. Current run comparison marks incompatible corpus versions, digest or profile, reports per-case changed/unchanged/unpaired results, and preserves the actual reference and candidate records. Additional resource and state component profiles have separate runner entry points; live state, maintenance and body qualification use their recorded isolated profiles.

## Planning and state component reference

The `component_baseline_corpus.json` profile supplements the connected association reference with small frozen graph-planning and CWM-A state histories. With a selected Sophia source checkout and its installed ordinary CPU interpreter, run from the Foundry repository root:

```bash
python -m tests.e2e.run_component_baseline \
  --sophia-dir /path/to/selected/sophia \
  --output /path/to/new-component-reference
```

The runner loads actual `Planner` and `CWMAStateService` component interfaces, captures graph actions, state envelopes/diffs, provenance, snapshots and measured component round trips, and writes the regular `BaselineRun` manifest and per-case artifacts. The frozen graph cases include a linear chain, converging prerequisites, two valid alternative achievers under reversed insertion order, a cycle and an unreachable target. The acceptable path set is separate from graph inputs. An independent topological-sort control uses the same graph. Four sequential entity operations are compared with a direct dictionary replacement/diff control. Alternative-order variants share a family and state operations share one history. A failed behavior outcome is preserved; execution errors make the reference incomplete.

This profile measures selected component behavior under supplied graphs and state values. Real service persistence, physical actions, learned goal selection and validation of external observations require the corresponding connected or body profiles. Compare only with runs using the same component protocol and corpus.

The manifest records the initial and final commit and working-tree status of both the Foundry and Sophia checkouts, including staged, unstaged and untracked paths. When a component cannot import or initialize, its actual cases are marked unmeasured with the setup error. Independent controls and the other available component can still run. The runner finalizes the available case artifacts and manifests as incomplete before exiting nonzero.

## Regenerating Stack Files

The stack files are generated from the shared template in `infra/test_stack/`:

```bash
poetry run render-test-stacks --repo logos
```

## Services

The test stack includes:

- **Neo4j 5.13.0** - Graph database (ports 7474, 7687)
- **Milvus v2.4.15** - Vector database (ports 37530 gRPC, 37091 metrics)
  - etcd v3.5.15 - Milvus metadata store
  - MinIO - Milvus object storage (ports 9000, 9001)
