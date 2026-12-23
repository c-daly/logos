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
from logos_observability import setup_service_telemetry, flush_telemetry, get_logger

# Load service configuration first, then initialize traces and metrics.
setup_service_telemetry("sophia")

# Get a structured logger
logger = get_logger("sophia.planner")

# At the end of the application lifespan or short-lived command:
flush_telemetry()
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
from logos_observability import setup_service_telemetry, get_logger

setup_service_telemetry("sophia")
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
from logos_observability import setup_service_telemetry, get_logger

setup_service_telemetry("hermes")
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
from logos_observability import setup_service_telemetry, get_logger

setup_service_telemetry("apollo-cli")
logger = get_logger("apollo.cli")

# Log user interactions
logger._log_event(
    event_type="user_command",
    command="plan",
    args=args
)
```

## Configuration

`setup_service_telemetry` uses `logos_config.OtelConfig`. Process environment variables
take precedence over an optional `env` mapping from a parsed service configuration file.

| Variable | Default | Purpose |
| --- | --- | --- |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://localhost:4317` | OTLP gRPC collector. An explicit empty value disables OTLP export. |
| `OTEL_SERVICE_NAME` | Service's supplied name | Identifies both trace and metric resources. |
| `OTEL_CONSOLE_EXPORT` | `false` | Enables console export for both signals. |
| `OTEL_SDK_DISABLED` | `false` | Skips initialization of both providers. Useful for isolated CI. |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | `3` | Per-attempt OTLP transport timeout in seconds. |
| `OTEL_EXPORTER_OTLP_INSECURE` | Endpoint scheme | Overrides transport security for gRPC. |
| `OTEL_METRIC_EXPORT_INTERVAL` | `60000` | Periodic metric export interval in milliseconds. |

Provider initialization is process-scoped. Repeating setup reuses the active providers,
so process settings should be finalized before initialization. The service should call
`flush_telemetry()` from its shutdown handler or CLI `finally` block to give queued
traces and metrics a bounded opportunity to export. The default flush budget is two
seconds. Successful flushing means that the SDK completed its work within that budget.
Collector reachability and delivery can be checked at the receiver. Collector failures
can result in lost telemetry. Legacy `setup_telemetry` and `setup_metrics` entry points
remain available for direct provider configuration.

## OpenTelemetry Collector Integration

For distributed traces in Grafana/Tempo and metrics in Prometheus:

1. Start the observability stack (from [`logos-otel`](https://github.com/c-daly/logos-otel)):
   ```bash
   cd ~/.claude/infra/otel
   ./start.sh
   ```

2. Launch an instrumented service with the settings above. Host processes use
   the default local gRPC endpoint. For a bridged container, `localhost` refers
   to the application container. Configure `OTEL_EXPORTER_OTLP_ENDPOINT` with the
   reachable gRPC address of the shared collector, such as a collector service
   name on a shared Docker network. Set the endpoint empty or disable the SDK
   when no collector is required.

3. Access Grafana dashboards at http://localhost:3000

The Foundry `scripts/start_services.sh` launcher leaves shared collector lifecycle
to `logos-otel`. To request collector startup along with the applications, set
`LOGOS_START_SERVICES_MANAGE_OTEL=1` and optionally set `LOGOS_OTEL_DIR` to its
installation directory. Stopping applications leaves the shared collector running.

See the [logos-otel README](https://github.com/c-daly/logos-otel) for complete documentation.

## See Also

- `docs/operations/PHASE2_VERIFY.md` - P2-M4 verification checklist
- `docs/architecture/PHASE2_SPEC.md` - Phase 2 specification (Diagnostics section)
- `examples/p2_m4_demo.py` - Example usage
