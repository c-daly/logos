"""
OpenTelemetry setup and structured logging for LOGOS components.

Provides tracer, meter, and logger instances configured with OpenTelemetry SDK.
Captures plan/state updates, process execution, and diagnostic events.
Metrics support for counters, histograms, and gauges.
"""

import json
import logging
from collections.abc import Mapping
from concurrent.futures import Future, TimeoutError
from datetime import datetime
from threading import RLock, Thread
from time import monotonic
from typing import Any

from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from pydantic import ValidationError

from logos_config import OtelConfig

try:
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
        OTLPMetricExporter,
    )
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

    OTLP_AVAILABLE = True
except ImportError:
    OTLP_AVAILABLE = False

_logger = logging.getLogger(__name__)
_provider_lock = RLock()
_tracer_provider: trace.TracerProvider | None = None
_meter_provider: metrics.MeterProvider | None = None
_owned_providers: list[TracerProvider | MeterProvider] = []
_pending_flush: tuple[Future[bool], float] | None = None
_flush_running = False


class StructuredLogger:
    """
    Structured logger that outputs JSON-formatted logs for easy parsing.
    Captures LOGOS-specific events like plan updates, state changes, and HCG operations.
    """

    def __init__(self, name: str, level: int = logging.INFO):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)

        # Configure JSON formatter if not already configured
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(JsonFormatter())
            self.logger.addHandler(handler)

    def log_plan_update(
        self,
        plan_uuid: str,
        action: str,
        details: dict[str, Any] | None = None,
    ):
        """Log a plan update event."""
        self._log_event(
            event_type="plan_update",
            plan_uuid=plan_uuid,
            action=action,
            details=details or {},
        )

    def log_state_change(
        self,
        entity_uuid: str,
        state_uuid: str,
        old_state: str | None = None,
        new_state: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        """Log a state change event."""
        self._log_event(
            event_type="state_change",
            entity_uuid=entity_uuid,
            state_uuid=state_uuid,
            old_state=old_state,
            new_state=new_state,
            details=details or {},
        )

    def log_process_execution(
        self,
        process_uuid: str,
        status: str,
        duration_ms: float | None = None,
        details: dict[str, Any] | None = None,
    ):
        """Log a process execution event."""
        self._log_event(
            event_type="process_execution",
            process_uuid=process_uuid,
            status=status,
            duration_ms=duration_ms,
            details=details or {},
        )

    def log_persona_entry(
        self,
        entry_uuid: str,
        summary: str,
        sentiment: str | None = None,
        related_process: str | None = None,
    ):
        """Log a persona diary entry creation."""
        self._log_event(
            event_type="persona_entry",
            entry_uuid=entry_uuid,
            summary=summary,
            sentiment=sentiment,
            related_process=related_process,
        )

    def log_emotion_state(
        self,
        emotion_uuid: str,
        emotion_type: str,
        intensity: float,
        context: str | None = None,
    ):
        """Log an emotion state generation from CWM-E."""
        self._log_event(
            event_type="emotion_state",
            emotion_uuid=emotion_uuid,
            emotion_type=emotion_type,
            intensity=intensity,
            context=context,
        )

    def _log_event(self, event_type: str, **kwargs):
        """Internal method to log structured events."""
        event = {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type,
            **kwargs,
        }
        self.logger.info(json.dumps(event))


class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # If the message is already JSON, parse it and merge
        try:
            parsed_message = json.loads(record.getMessage())
            if isinstance(parsed_message, dict):
                log_data.update(parsed_message)
                log_data.pop("message", None)  # Remove redundant message field
        except (json.JSONDecodeError, ValueError):
            pass

        return json.dumps(log_data)


def setup_telemetry(
    service_name: str = "logos-service",
    export_to_console: bool = True,
    otlp_endpoint: str | None = None,
    *,
    otlp_timeout_seconds: int | None = None,
    insecure: bool | None = True,
    shutdown_on_exit: bool = True,
) -> trace.TracerProvider:
    """
    Configure the process tracer provider once and return the active provider.

    Args:
        service_name: Name of the service for trace identification
        export_to_console: If True, export spans to console (dev mode)
        otlp_endpoint: Optional OTLP collector endpoint (e.g., "http://localhost:4317")

    Returns:
        Configured TracerProvider instance
    """
    global _tracer_provider

    with _provider_lock:
        if _tracer_provider is not None:
            return _tracer_provider

        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource, shutdown_on_exit=shutdown_on_exit)
        if export_to_console:
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        if otlp_endpoint:
            if OTLP_AVAILABLE:
                try:
                    exporter = OTLPSpanExporter(
                        endpoint=otlp_endpoint,
                        insecure=insecure,
                        timeout=otlp_timeout_seconds,
                    )
                    provider.add_span_processor(BatchSpanProcessor(exporter))
                    _logger.info("OTLP trace exporter configured for %s", service_name)
                except Exception as error:
                    _logger.warning(
                        "Could not configure OTLP traces (%s)", type(error).__name__
                    )
            else:
                _logger.warning("OTLP trace exporter is unavailable")

        trace.set_tracer_provider(provider)
        _tracer_provider = trace.get_tracer_provider()
        if _tracer_provider is provider:
            _owned_providers.append(provider)
        else:
            provider.shutdown()
        return _tracer_provider


def get_tracer(name: str) -> trace.Tracer:
    """
    Get a tracer instance for the given name.

    Args:
        name: Name/module for the tracer

    Returns:
        Tracer instance
    """
    return trace.get_tracer(name)


def get_logger(name: str, level: int = logging.INFO) -> StructuredLogger:
    """
    Get a structured logger instance.

    Args:
        name: Logger name
        level: Log level

    Returns:
        StructuredLogger instance
    """
    return StructuredLogger(name, level)


def setup_metrics(
    service_name: str = "logos-service",
    export_to_console: bool = True,
    otlp_endpoint: str | None = None,
    export_interval_millis: int = 60000,
    *,
    otlp_timeout_seconds: int | None = None,
    insecure: bool | None = True,
    shutdown_on_exit: bool = True,
) -> metrics.MeterProvider:
    """
    Configure the process meter provider once and return the active provider.

    Args:
        service_name: Name of the service for metric identification
        export_to_console: If True, export metrics to console (dev mode)
        otlp_endpoint: Optional OTLP collector endpoint (e.g., "http://localhost:4317")
        export_interval_millis: Metric export interval in milliseconds (default: 60000)

    Returns:
        Configured MeterProvider instance
    """
    global _meter_provider

    with _provider_lock:
        if _meter_provider is not None:
            return _meter_provider

        resource = Resource.create({"service.name": service_name})
        readers = []
        if export_to_console:
            readers.append(
                PeriodicExportingMetricReader(
                    ConsoleMetricExporter(),
                    export_interval_millis=export_interval_millis,
                )
            )
        if otlp_endpoint:
            if OTLP_AVAILABLE:
                try:
                    exporter = OTLPMetricExporter(
                        endpoint=otlp_endpoint,
                        insecure=insecure,
                        timeout=otlp_timeout_seconds,
                    )
                    readers.append(
                        PeriodicExportingMetricReader(
                            exporter, export_interval_millis=export_interval_millis
                        )
                    )
                    _logger.info("OTLP metric exporter configured for %s", service_name)
                except Exception as error:
                    _logger.warning(
                        "Could not configure OTLP metrics (%s)", type(error).__name__
                    )
            else:
                _logger.warning("OTLP metric exporter is unavailable")

        provider = MeterProvider(
            resource=resource, metric_readers=readers, shutdown_on_exit=shutdown_on_exit
        )
        metrics.set_meter_provider(provider)
        _meter_provider = metrics.get_meter_provider()
        if _meter_provider is provider:
            _owned_providers.append(provider)
        else:
            provider.shutdown()
        return _meter_provider


def setup_service_telemetry(
    default_service_name: str,
    *,
    config: OtelConfig | None = None,
    env: Mapping[str, str] | None = None,
) -> None:
    """Initialize optional traces and metrics from a service's effective settings.

    Call after loading configuration and before instrumenting the service. The
    process providers stay active through repeated application lifespans. Call
    ``flush_telemetry`` at service or command shutdown.
    """
    try:
        settings = config if config is not None else OtelConfig.from_environment(env)
    except ValidationError:
        _logger.warning("Invalid OpenTelemetry configuration; telemetry disabled")
        return
    if settings.sdk_disabled:
        _logger.info("OpenTelemetry SDK disabled for %s", default_service_name)
        return

    service_name = settings.service_name or default_service_name
    # SDK versions used by Foundry can spend over a minute retrying an absent
    # collector during automatic atexit shutdown. The service owns a bounded
    # flush instead, while the background exporters remain process-scoped.
    with _provider_lock:
        try:
            setup_telemetry(
                service_name,
                settings.console_export,
                settings.exporter_otlp_endpoint,
                otlp_timeout_seconds=settings.exporter_otlp_timeout,
                insecure=settings.exporter_otlp_insecure,
                shutdown_on_exit=False,
            )
        except Exception as error:
            _logger.warning(
                "Could not initialize trace provider (%s)", type(error).__name__
            )
        try:
            setup_metrics(
                service_name,
                settings.console_export,
                settings.exporter_otlp_endpoint,
                settings.metric_export_interval,
                otlp_timeout_seconds=settings.exporter_otlp_timeout,
                insecure=settings.exporter_otlp_insecure,
                shutdown_on_exit=False,
            )
        except Exception as error:
            _logger.warning(
                "Could not initialize metric provider (%s)", type(error).__name__
            )
    if not settings.exporter_otlp_endpoint and not settings.console_export:
        _logger.info("OpenTelemetry configured without exporters for %s", service_name)


def _flush_providers(
    providers: tuple[TracerProvider | MeterProvider, ...], deadline: float
) -> bool:
    success = True
    for provider in providers:
        remaining = int((deadline - monotonic()) * 1000)
        if remaining <= 0:
            success = False
            break
        try:
            success = bool(provider.force_flush(timeout_millis=remaining)) and success
        except Exception as error:
            _logger.warning("OpenTelemetry flush failed (%s)", type(error).__name__)
            success = False
    return success


def _flush_loop() -> None:
    global _pending_flush, _flush_running
    while True:
        with _provider_lock:
            if _pending_flush is None:
                _flush_running = False
                return
            future, deadline = _pending_flush
            _pending_flush = None
            providers = tuple(_owned_providers)
        future.set_result(_flush_providers(providers, deadline))


def flush_telemetry(timeout_millis: int = 2000) -> bool:
    """Best-effort flush within one deadline, without shutting global providers.

    The locked SDK's metric reader can block during OTLP retry even when given
    a timeout. Run flush on a daemon thread so that a collector failure cannot
    delay a service indefinitely. Calls arriving during an active pass share
    the next pending pass, so spans emitted since the active pass are flushed.
    A true result means the SDK finished flushing within budget. Check delivery
    at the receiver.
    """
    deadline = monotonic() + max(0, timeout_millis) / 1000
    global _pending_flush, _flush_running
    with _provider_lock:
        if not _owned_providers:
            return True
        if _pending_flush is None:
            future: Future[bool] = Future()
            _pending_flush = (future, deadline)
        else:
            future, pending_deadline = _pending_flush
            _pending_flush = (future, max(deadline, pending_deadline))
        if not _flush_running:
            _flush_running = True
            Thread(
                target=_flush_loop,
                name="logos-telemetry-flush",
                daemon=True,
            ).start()
    try:
        return future.result(timeout=max(0, deadline - monotonic()))
    except TimeoutError:
        _logger.warning("OpenTelemetry flush deadline exceeded")
        return False


def get_meter(name: str, version: str = "1.0.0") -> metrics.Meter:
    """
    Get a meter instance for the given name.

    Args:
        name: Name/module for the meter (e.g., "sophia.jepa")
        version: Optional version string for the meter

    Returns:
        Meter instance for creating counters, histograms, gauges
    """
    return metrics.get_meter(name, version=version)
