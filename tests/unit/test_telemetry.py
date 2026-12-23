"""Telemetry configuration, actual OTLP export, and optional service lifecycle."""

import os
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

from logos_config import OtelConfig

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def isolated_otel_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # The host may have a shared collector or remote credentials. Qualification
    # must export only to the explicit disposable receiver used in the test.
    for key in tuple(os.environ):
        if key.startswith("OTEL_"):
            monkeypatch.delenv(key)


def run_isolated(code: str, timeout: float = 12) -> None:
    result = subprocess.run(
        [sys.executable, "-c", dedent(code)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_effective_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        OtelConfig.from_environment().exporter_otlp_endpoint == "http://localhost:4317"
    )
    env = {
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4317",
        "OTEL_SERVICE_NAME": "container-service",
        "OTEL_METRIC_EXPORT_INTERVAL": "2500",
        "OTEL_CONSOLE_EXPORT": "true",
    }
    config = OtelConfig.from_environment(env)
    assert config.exporter_otlp_endpoint == "http://collector:4317"
    assert config.service_name == "container-service"
    assert config.metric_export_interval == 2500
    assert config.console_export
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    assert OtelConfig.from_environment(env).exporter_otlp_endpoint == ""
    assert OtelConfig.from_environment(env).sdk_disabled


def test_locked_http_instrumentors_import() -> None:
    """Service instrumentation must load with the installed Foundry dependencies."""
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

    assert callable(FastAPIInstrumentor.instrument_app)
    assert callable(HTTPXClientInstrumentor.instrument)


@pytest.mark.parametrize(
    "settings",
    [
        {"OTEL_SDK_DISABLED": "true"},
        {"OTEL_METRIC_EXPORT_INTERVAL": "invalid"},
    ],
)
def test_disabled_or_invalid_config_does_not_initialize_sdk(
    settings: dict[str, str]
) -> None:
    run_isolated(
        f"""
        from opentelemetry import metrics, trace
        from logos_observability import flush_telemetry, setup_service_telemetry

        before_trace = trace.get_tracer_provider()
        before_meter = metrics.get_meter_provider()
        setup_service_telemetry("qualification-disabled", env={settings!r})
        assert trace.get_tracer_provider() is before_trace
        assert metrics.get_meter_provider() is before_meter
        assert flush_telemetry()
        """
    )


def test_exports_to_disposable_otlp_receiver_and_reuses_providers() -> None:
    run_isolated(
        """
        from concurrent.futures import ThreadPoolExecutor

        import grpc
        from opentelemetry import metrics, trace
        from opentelemetry.proto.collector.metrics.v1 import (
            metrics_service_pb2, metrics_service_pb2_grpc,
        )
        from opentelemetry.proto.collector.trace.v1 import (
            trace_service_pb2, trace_service_pb2_grpc,
        )
        from logos_observability import (
            flush_telemetry, get_meter, get_tracer, setup_service_telemetry,
        )

        traces = []
        measurements = []

        class TraceReceiver(trace_service_pb2_grpc.TraceServiceServicer):
            def Export(self, request, context):
                traces.extend(request.resource_spans)
                return trace_service_pb2.ExportTraceServiceResponse()

        class MetricReceiver(metrics_service_pb2_grpc.MetricsServiceServicer):
            def Export(self, request, context):
                measurements.extend(request.resource_metrics)
                return metrics_service_pb2.ExportMetricsServiceResponse()

        with ThreadPoolExecutor(max_workers=2) as pool:
            server = grpc.server(pool)
            port = server.add_insecure_port("127.0.0.1:0")
            assert port > 0
            trace_service_pb2_grpc.add_TraceServiceServicer_to_server(TraceReceiver(), server)
            metrics_service_pb2_grpc.add_MetricsServiceServicer_to_server(MetricReceiver(), server)
            server.start()
            try:
                env = {
                    "OTEL_EXPORTER_OTLP_ENDPOINT": f"http://127.0.0.1:{port}",
                    "OTEL_SERVICE_NAME": "qualification-receiver",
                }
                setup_service_telemetry("default", env=env)
                tracer_provider = trace.get_tracer_provider()
                meter_provider = metrics.get_meter_provider()
                setup_service_telemetry("repeated", env=env)
                assert trace.get_tracer_provider() is tracer_provider
                assert metrics.get_meter_provider() is meter_provider
                tracer = get_tracer("qualification")
                counter = get_meter("qualification").create_counter("qualification.requests")
                with tracer.start_as_current_span("qualification.first") as span:
                    span.set_attribute("case", "first")
                    counter.add(1)
                assert flush_telemetry(5000)

                # A second application lifespan must still be able to export.
                with tracer.start_as_current_span("qualification.second"):
                    counter.add(2)
                assert flush_telemetry(5000)
                assert [span.name for group in traces for scope in group.scope_spans
                        for span in scope.spans] == ["qualification.first", "qualification.second"]
                assert all(any(a.key == "service.name" and
                               a.value.string_value == "qualification-receiver"
                               for a in group.resource.attributes)
                           for group in [*traces, *measurements])
                values = [point.as_int for group in measurements
                          for scope in group.scope_metrics for metric in scope.metrics
                          if metric.name == "qualification.requests" for point in metric.sum.data_points]
                assert values == [1, 3], values
            finally:
                server.stop(0).wait(timeout=2)
        """
    )


def test_external_providers_remain_owned_by_their_installer() -> None:
    run_isolated(
        """
        from opentelemetry import metrics, trace
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.trace import TracerProvider
        from logos_observability import flush_telemetry, setup_service_telemetry

        external_trace = TracerProvider(shutdown_on_exit=False)
        external_meter = MeterProvider(shutdown_on_exit=False)
        trace.set_tracer_provider(external_trace)
        metrics.set_meter_provider(external_meter)
        def forbidden_flush(*args, **kwargs):
            raise AssertionError("external provider is not owned by LOGOS")
        external_trace.force_flush = forbidden_flush
        external_meter.force_flush = forbidden_flush
        setup_service_telemetry("qualification-external", env={"OTEL_EXPORTER_OTLP_ENDPOINT": ""})
        assert trace.get_tracer_provider() is external_trace
        assert metrics.get_meter_provider() is external_meter
        assert flush_telemetry()
        """
    )


def test_unavailable_receiver_cannot_delay_command_exit() -> None:
    run_isolated(
        """
        import socket
        from time import monotonic
        from logos_observability import flush_telemetry, get_meter, get_tracer, setup_service_telemetry

        # Reserve a local port that cannot have a collector listening on it.
        with socket.socket() as port_reservation:
            port_reservation.bind(("127.0.0.1", 0))
            port = port_reservation.getsockname()[1]
            setup_service_telemetry("qualification-unavailable", env={
                "OTEL_EXPORTER_OTLP_ENDPOINT": f"http://127.0.0.1:{port}",
                "OTEL_EXPORTER_OTLP_TIMEOUT": "1",
            })
            get_meter("qualification").create_counter("qualification.requests").add(1)
            # Metrics refresh is synchronous in the locked SDK, including its
            # retry loop. A short-lived command must be able to leave promptly.
            start = monotonic()
            assert not flush_telemetry(150)
            assert monotonic() - start < 2
            with get_tracer("qualification").start_as_current_span("qualification.operation"):
                pass
            start = monotonic()
            assert not flush_telemetry(150)
            assert monotonic() - start < 2
        """,
        timeout=6,
    )


def test_overlapping_flush_waits_for_a_new_pass() -> None:
    run_isolated(
        """
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from time import monotonic

        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
        from logos_observability import flush_telemetry, telemetry

        exporter = InMemorySpanExporter()
        provider = TracerProvider(shutdown_on_exit=False)
        provider.add_span_processor(BatchSpanProcessor(exporter, schedule_delay_millis=60000))
        tracer = provider.get_tracer('qualification')
        metric_started, metric_release = Event(), Event()

        class BlockingMetrics:
            calls = 0

            def force_flush(self, timeout_millis):
                self.calls += 1
                if self.calls == 1:
                    metric_started.set()
                    assert metric_release.wait(4)
                return True

        blocker = BlockingMetrics()
        telemetry._owned_providers.extend([provider, blocker])
        with tracer.start_as_current_span('first'):
            pass
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(flush_telemetry, 5000)
            assert metric_started.wait(3)
            assert [span.name for span in exporter.get_finished_spans()] == ['first']
            with tracer.start_as_current_span('final'):
                pass
            second = pool.submit(flush_telemetry, 5000)
            try:
                deadline = monotonic() + 2
                while monotonic() < deadline:
                    with telemetry._provider_lock:
                        if telemetry._pending_flush is not None:
                            break
                    Event().wait(0.01)
                else:
                    raise AssertionError('overlapping call did not queue a fresh pass')
            finally:
                metric_release.set()
            assert first.result(timeout=5)
            assert second.result(timeout=5)
        assert [span.name for span in exporter.get_finished_spans()] == ['first', 'final']
        assert blocker.calls == 2
        provider.shutdown()
        """
    )


def test_unavailable_exporter() -> None:
    run_isolated(
        """
        from logos_observability import flush_telemetry, get_meter, get_tracer, setup_service_telemetry
        from logos_observability import telemetry
        telemetry.OTLP_AVAILABLE = False
        setup_service_telemetry("qualification-no-exporter", env={
            "OTEL_EXPORTER_OTLP_ENDPOINT": "http://not-a-collector.invalid:4317"
        })
        with get_tracer("qualification").start_as_current_span("qualification.operation"):
            get_meter("qualification").create_counter("qualification.requests").add(1)
        assert flush_telemetry()
        """
    )


def test_demo_capture_uses_shared_stack_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from scripts.demo_capture.capture_demo import DemoCapture

    responses = {
        "http://localhost:8889/metrics": (0, ""),
        "http://localhost:3200/ready": (0, "ready"),
        "http://localhost:9090/-/ready": (0, "ready"),
        "http://localhost:3000/api/health": (22, ""),
        "http://localhost:3200/api/search?tags=service.name=sophia&limit=10": (
            0,
            '{"traces": []}',
        ),
    }

    def run_curl(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert "-fsS" in args
        if args[-1] == "http://localhost:8889/metrics":
            assert "-o" in args and "/dev/null" in args
        returncode, stdout = responses.pop(args[-1])
        return subprocess.CompletedProcess(args, returncode, stdout=stdout)

    monkeypatch.setattr(subprocess, "run", run_curl)
    capture = DemoCapture(str(tmp_path))
    capture.capture_otel_metrics()
    data = json.loads(next(tmp_path.glob("otel_metrics_*.json")).read_text())
    assert not responses
    assert data["collector_health"]["status"] == "reachable"
    assert data["prometheus_health"]["status"] == "ready"
    assert data["grafana_status"]["status"] == "unhealthy"


def test_explicit_blank_endpoint() -> None:
    run_isolated(
        """
        from logos_observability import flush_telemetry, get_meter, get_tracer, setup_service_telemetry
        from logos_observability import telemetry
        attempted = []
        def forbidden_exporter(*args, **kwargs):
            attempted.append(True)
            raise AssertionError("OTLP export attempted with an empty endpoint")
        telemetry.OTLPSpanExporter = forbidden_exporter
        telemetry.OTLPMetricExporter = forbidden_exporter
        setup_service_telemetry("qualification-local-only", env={"OTEL_EXPORTER_OTLP_ENDPOINT": ""})
        assert not attempted
        with get_tracer("qualification").start_as_current_span("qualification.operation"):
            get_meter("qualification").create_counter("qualification.requests").add(1)
        assert flush_telemetry()
        """
    )
