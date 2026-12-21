"""Redis pub/sub event bus for LOGOS services.

Provides a thin wrapper over redis-py pub/sub for inter-service
event communication. Events use a standard envelope format with
event_type, source, timestamp, and payload.

Channel naming convention: logos:<service>:<event_type>
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from threading import Condition, Event, Thread, current_thread
from typing import Any

import redis

from logos_config.settings import RedisConfig

logger = logging.getLogger(__name__)


class EventBus:
    """Redis pub/sub event bus for LOGOS services."""

    def __init__(self, redis_config: RedisConfig) -> None:
        self._redis = redis.from_url(redis_config.url)
        self._pubsub = self._redis.pubsub()
        self._listener_condition = Condition()
        self._stop_requested = Event()
        self._listener: Thread | None = None
        self._closed = False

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
        self._redis.publish(channel, json.dumps(envelope))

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

        with self._listener_condition:
            if self._closed:
                raise RuntimeError("EventBus is closed")
            if self._stop_requested.is_set() and self._listener is not None:
                raise RuntimeError("EventBus listener is stopping")
            self._pubsub.subscribe(**{channel: _handler})
            self._stop_requested.clear()

    def listen(self) -> None:
        """Blocking listen loop. Run in a background thread.

        Call stop() from another thread to terminate.
        """
        with self._listener_condition:
            if self._closed or self._stop_requested.is_set():
                return
            if self._listener is not None:
                raise RuntimeError("EventBus already has a listener")
            self._listener = current_thread()

        try:
            while not self._stop_requested.is_set():
                self._pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
        finally:
            with self._listener_condition:
                try:
                    # Perform unsubscribe or close only after get_message returns.
                    if self._closed:
                        self._close_connections()
                    elif self._stop_requested.is_set():
                        self._pubsub.unsubscribe()
                finally:
                    self._listener = None
                    self._listener_condition.notify_all()

    def stop(self) -> None:
        """Signal the listen loop to stop."""
        with self._listener_condition:
            if self._closed:
                return
            self._stop_requested.set()
            if self._listener is None:
                self._pubsub.unsubscribe()

    def close(self) -> None:
        """Stop listening and close connections once the active read returns.

        A callback may close its own bus. In that case the listener performs
        cleanup as it exits, avoiding a wait on itself.
        """
        with self._listener_condition:
            if not self._closed:
                self._closed = True
                self._stop_requested.set()
                if self._listener is None:
                    self._close_connections()
                    return
            if self._listener is not current_thread():
                self._listener_condition.wait_for(lambda: self._listener is None)

    def _close_connections(self) -> None:
        try:
            self._pubsub.unsubscribe()
        except Exception:
            pass
        try:
            self._pubsub.close()
        except Exception:
            pass
        try:
            self._redis.close()
        except Exception:
            pass
