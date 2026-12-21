"""Redis pub/sub event bus for LOGOS services.

Provides a thin wrapper over redis-py pub/sub for inter-service
event communication. Events use a standard envelope format with
event_type, source, timestamp, and payload.

Channel naming convention: logos:<service>:<event_type>
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from threading import Event, Lock, RLock, Thread, current_thread
from typing import Any

import redis

from logos_config.settings import RedisConfig

logger = logging.getLogger(__name__)


class EventBus:
    """Redis pub/sub event bus for LOGOS services."""

    def __init__(self, redis_config: RedisConfig) -> None:
        self._redis = redis.from_url(redis_config.url)
        self._pubsub = self._redis.pubsub()
        self._state_lock = Lock()
        self._pubsub_lock = RLock()
        self._stop_requested = Event()
        self._listener: Thread | None = None
        self._active_operations: Counter[Thread] = Counter()
        self._unsubscribe_pending = False
        self._closed = False
        self._cleanup_started = False
        self._cleanup_complete = Event()

    def publish(self, channel: str, event: dict) -> None:
        """Publish an event to a channel.

        The event dict should contain event_type, source, and payload.
        A timestamp is added automatically.
        """
        envelope = {
            "event_type": event.get("event_type", "unknown"),
            "source": event.get("source", "unknown"),
            "timestamp": datetime.now(UTC).isoformat(),
            "payload": event.get("payload", {}),
        }
        with self._state_lock:
            if self._closed:
                raise RuntimeError("EventBus is closed")
            self._active_operations[current_thread()] += 1
        try:
            self._redis.publish(channel, json.dumps(envelope))
        finally:
            self._finish_operation()

    def subscribe(self, channel: str, callback: Callable[[dict], None]) -> None:
        """Subscribe to a channel with a callback.

        The callback receives the parsed event dict (envelope).
        """

        def _handler(message: dict[str, Any]) -> None:
            try:
                data = json.loads(message["data"])
                callback(data)
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning("Failed to parse event on %s: %s", channel, e)

        with self._state_lock:
            if self._closed:
                raise RuntimeError("EventBus is closed")
        with self._pubsub_lock:
            with self._state_lock:
                if self._closed:
                    raise RuntimeError("EventBus is closed")
                if self._stop_requested.is_set() and self._listener is not None:
                    raise RuntimeError("EventBus listener is stopping")
                self._active_operations[current_thread()] += 1
                unsubscribe_first = self._unsubscribe_pending
                self._unsubscribe_pending = False
                self._stop_requested.clear()
            try:
                if unsubscribe_first:
                    self._unsubscribe_channels()
                self._pubsub.subscribe(**{channel: _handler})
            finally:
                self._finish_operation()

    def listen(self) -> None:
        """Blocking listen loop. Run in a background thread.

        Call stop() from another thread to terminate.
        """
        with self._state_lock:
            if self._closed or self._stop_requested.is_set():
                return
            if self._listener is not None:
                raise RuntimeError("EventBus already has a listener")
            self._listener = current_thread()
            self._active_operations[current_thread()] += 1

        try:
            while not self._stop_requested.is_set():
                with self._pubsub_lock:
                    if not self._stop_requested.is_set():
                        self._pubsub.get_message(
                            ignore_subscribe_messages=True, timeout=1.0
                        )
        except redis.RedisError:
            if not self._stop_requested.is_set():
                raise
            logger.debug("Redis listener disconnected during shutdown", exc_info=True)
        finally:
            try:
                with self._pubsub_lock:
                    with self._state_lock:
                        self._listener = None
                    self._unsubscribe_pending_channels()
            finally:
                self._finish_operation()

    def stop(self) -> None:
        """Signal the listen loop to stop."""
        with self._state_lock:
            if self._closed or self._stop_requested.is_set():
                return
            self._stop_requested.set()
            self._unsubscribe_pending = True
            if self._listener is None:
                # An idle or still-starting subscription may be doing I/O.
                # Let a worker unsubscribe without blocking the stop caller.
                worker = Thread(
                    target=self._unsubscribe_after_stop,
                    name="eventbus-unsubscribe",
                    daemon=True,
                )
                self._active_operations[worker] += 1
                worker.start()

    def close(self, timeout: float = 1.0) -> None:
        """Request shutdown and wait up to timeout seconds for connection cleanup.

        Cleanup is deferred until outstanding operations finish. A callback
        can close its own bus without waiting on itself. Pass zero to request
        shutdown without waiting.
        """
        with self._state_lock:
            if not self._closed:
                self._closed = True
                self._stop_requested.set()
                self._start_cleanup_if_idle()
            if current_thread() in self._active_operations:
                return
        if timeout > 0 and not self._cleanup_complete.wait(timeout):
            logger.warning("EventBus shutdown deferred until active operations finish")

    def _finish_operation(self) -> None:
        with self._state_lock:
            thread = current_thread()
            self._active_operations[thread] -= 1
            if not self._active_operations[thread]:
                del self._active_operations[thread]
            self._start_cleanup_if_idle()

    def _start_cleanup_if_idle(self) -> None:
        """Schedule connection cleanup once, with the state lock held."""
        if self._closed and not self._active_operations and not self._cleanup_started:
            self._cleanup_started = True
            Thread(
                target=self._close_connections, name="eventbus-close", daemon=True
            ).start()

    def _unsubscribe_after_stop(self) -> None:
        try:
            with self._pubsub_lock:
                self._unsubscribe_pending_channels()
        finally:
            self._finish_operation()

    def _unsubscribe_pending_channels(self) -> None:
        """Unsubscribe on stop, with the pubsub lock held."""
        with self._state_lock:
            if self._closed or not self._unsubscribe_pending:
                return
            self._unsubscribe_pending = False
        self._unsubscribe_channels()

    def _unsubscribe_channels(self) -> None:
        try:
            self._pubsub.unsubscribe()
        except redis.RedisError:
            logger.debug("Redis disconnected during unsubscribe", exc_info=True)

    def _close_connections(self) -> None:
        try:
            try:
                self._pubsub.close()
            except Exception:
                logger.debug("Error closing EventBus subscriber", exc_info=True)
            try:
                self._redis.close()
            except Exception:
                logger.debug("Error closing EventBus publisher", exc_info=True)
        finally:
            self._cleanup_complete.set()
