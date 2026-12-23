# LOGOS Observability Module

OpenTelemetry-based observability stack for LOGOS services.

## Overview

The `logos_observability` module provides:
- **Structured logging** with JSON output for easy parsing
- **OpenTelemetry integration** for distributed tracing
- **Telemetry exporter** for capturing events to local files or external collectors

## Usage

### Basic Setup

```python
from logos_observability import setup_telemetry, get_logger

# Initialize OpenTelemetry with console export (dev mode)
setup_telemetry(service_name="sophia", export_to_console=True)

# Initialize with OTLP export to collector (production)
setup_telemetry(
    service_name="sophia", 
    export_to_console=False,
    otlp_endpoint="http://localhost:4317"
)

# Get a structured logger
logger = get_logger("sophia.planner")
```

### Logging Events

The structured logger provides specialized methods for LOGOS events:

```python
# Log plan updates
logger.log_plan_update(
    plan_uuid="plan-123",
    action="created",
    details={"goal": "pick and place", "steps": 5}
)

# Log state changes
logger.log_state_change(
    entity_uuid="entity-456",
    state_uuid="state-789",
    old_state="idle",
    new_state="moving"
)

# Log process execution
logger.log_process_execution(
    process_uuid="process-101",
    status="completed",
    duration_ms=1250.5
)

# Log persona entries
logger.log_persona_entry(
    entry_uuid="entry-202",
    summary="Successfully completed task",
    sentiment="confident"
)

# Log emotion states
logger.log_emotion_state(
    emotion_uuid="emotion-303",
    emotion_type="confident",
    intensity=0.85,
    context="After successful task completion"
)
```

### Telemetry Export

Export telemetry events to local files:

```python
from logos_observability import TelemetryExporter

# Initialize exporter
exporter = TelemetryExporter(output_dir="/tmp/logos_telemetry")

# Export events
event = {
    "timestamp": "2025-11-19T23:00:00Z",
    "event_type": "plan_update",
    "plan_uuid": "plan-123",
    "action": "created"
}
exporter.export_event(event)

# Retrieve events
events = exporter.get_events(event_type="plan_update")

# Get summary
summary = exporter.get_summary()
print(summary)
```

## Output Format

Events are stored as JSON Lines (JSONL) files:

```bash
/tmp/logos_telemetry/
├── plan_update_2025-11-19.jsonl
├── state_change_2025-11-19.jsonl
├── persona_entry_2025-11-19.jsonl
└── emotion_state_2025-11-19.jsonl
```

Each line is a valid JSON object:

```json
{"timestamp": "2025-11-19T23:00:00Z", "event_type": "plan_update", "plan_uuid": "plan-123", "action": "created"}
```

## Integration with Services

### Sophia Service

```python
from logos_observability import setup_telemetry, get_logger

setup_telemetry(service_name="sophia")
logger = get_logger("sophia.orchestrator")

# In planner
logger.log_plan_update(plan_uuid=plan.uuid, action="validated")

# In executor
logger.log_process_execution(
    process_uuid=process.uuid,
    status="completed",
    duration_ms=duration
)
```

### Hermes Service

```python
from logos_observability import setup_telemetry, get_logger

setup_telemetry(service_name="hermes")
logger = get_logger("hermes.embedding")

# Log embedding creation
logger._log_event(
    event_type="embedding_created",
    embedding_id=embedding_id,
    text_length=len(text),
    model=model_name
)
```

### Apollo Client

```python
from logos_observability import setup_telemetry, get_logger

setup_telemetry(service_name="apollo-cli")
logger = get_logger("apollo.cli")

# Log user interactions
logger._log_event(
    event_type="user_command",
    command="plan",
    args=args
)
```

## Configuration

Environment variables for configuration:

- `LOGOS_TELEMETRY_DIR` - Output directory for telemetry files (default: `/tmp/logos_telemetry`)
- `LOGOS_TELEMETRY_CONSOLE` - Enable console output (default: `false`)
- `LOGOS_SERVICE_NAME` - Service name for telemetry (default: `logos-service`)
- `OTEL_EXPORTER_OTLP_ENDPOINT` - OTLP collector endpoint (default: none, e.g., `http://localhost:4317`)

## OpenTelemetry Collector Integration

For distributed tracing with Grafana/Tempo:

1. Start the observability stack (from [`logos-otel`](https://github.com/c-daly/logos-otel)):
   ```bash
   cd ~/.claude/infra/otel
   ./start.sh
   ```

2. Configure your service:
   ```python
   import os
   from logos_observability import setup_telemetry
   
   setup_telemetry(
       service_name="sophia",
       export_to_console=False,
       otlp_endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
   )
   ```

3. Access Grafana dashboards at http://localhost:3000

See the [logos-otel README](https://github.com/c-daly/logos-otel) for complete documentation.

## Cognitive inspection and baseline wire models

`logos_observability.cognition` contains versioned evidence, correlation, inspection
and baseline-artifact models for producer-owned diagnostic interfaces. Services
project actual processing records through those models; tracing and exporting remain
operational concerns. Reference an observed occurrence, decision or graph identity
directly, include the producer's actual outcome, and report unavailable or partially
instrumented evidence explicitly. A missing measurement is `null`, whereas a
measured zero is `0`. Context generation remains an opaque string. Source occurrence
and production time have separate fields from the time a processing stage was
observed; a producer records only stamps it actually has.

The additive Sophia and Hermes inspection contracts are read-only and authenticated.

| Operation | Sophia | Hermes |
| --- | --- | --- |
| `GET /diagnostics/cognition/scopes` | Life, conversation or request scope listing | |
| `GET /diagnostics/cognition/timeline` | Observed processing and retained evidence | Observed producer and delivery evidence |
| `GET /diagnostics/cognition/events/{record_id}` | Selected source record | Selected source record |
| `GET /diagnostics/cognition/events/{record_id}/readback` | Selected retained material and verification source | |

A timeline cursor continues the same bounded snapshot and filters. The caller can
start a fresh life-sequence snapshot using `after_sequence` after completing the
previous page sequence. `high_watermark` reports the captured bound even when a
filter yields no records. Producers without life-sequence capture leave the
watermark absent. Verify that a readback explicitly reports `verified_retained`
before claiming direct retained-material verification. `journal` identifies
recorded journal content. Shared evidence references link owner records without
implying that evidence participated in a later decision. Inspection supports
authorized details; raw provider input and decoded material must stay out of
operational spans and metrics.

`BaselineRun` combines a reproducible run manifest with per-case results and stable
capability, family and intervention identities. Actual results, failures, omissions,
measurements and artifact digests remain attributable and comparable. Persist run
artifacts independently of the model instance and retain earlier immutable runs.

The shared schema document under `contracts/schemas/cognitive-inspection.yaml`
can validate recorded runs. The service OpenAPI files embed their generated common
component definitions for consistent SDK generation. The generation script corrects
serialization of closed inspection objects in both SDK languages: Python datetimes
serialize as JSON values and TypeScript emits only the declared wire keys. Actual
decode/encode and JSON Schema validation tests protect the resulting wire format.
After editing the Foundry wire models, regenerate those components and the SDKs
from the repository root:

```bash
poetry run python -m scripts.render_cognitive_inspection_schema
./scripts/generate-sdks.sh
poetry run pytest tests/unit/test_cognitive_inspection_contract.py
bash scripts/test-inspection-sdk-roundtrip.sh
```

## See Also

- `docs/operations/PHASE2_VERIFY.md` - P2-M4 verification checklist
- `docs/architecture/PHASE2_SPEC.md` - Phase 2 specification (Diagnostics section)
- `examples/p2_m4_demo.py` - Example usage
