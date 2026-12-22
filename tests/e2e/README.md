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
