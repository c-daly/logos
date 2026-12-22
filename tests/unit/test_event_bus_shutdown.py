"""EventBus lifecycle regressions without a running Redis server."""

from threading import Event, Thread, current_thread
from unittest.mock import Mock

import pytest
import redis

from logos_config.settings import RedisConfig
from logos_events import EventBus


@pytest.mark.parametrize("stop_first", [False, True])
def test_close_waits_for_active_redis_read(monkeypatch, stop_first):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)

    read_started = Event()
    finish_read = Event()
    close_started = Event()
    close_returned = Event()

    def read_message(**kwargs):
        read_started.set()
        if not finish_read.wait(timeout=5):
            raise TimeoutError("test did not release the Redis read")

    pubsub.get_message.side_effect = read_message
    bus = EventBus(RedisConfig())
    listener = Thread(target=bus.listen, daemon=True)

    def close_bus():
        close_started.set()
        bus.close()
        close_returned.set()

    closer = Thread(target=close_bus, daemon=True)
    listener.start()
    try:
        assert read_started.wait(timeout=2)
        if stop_first:
            bus.stop()
        closer.start()
        assert close_started.wait(timeout=2)

        # The reader is still inside get_message. Neither thread can return
        # from close or touch the subscriber connection until it is released.
        assert not close_returned.wait(timeout=0.2)
        pubsub.unsubscribe.assert_not_called()
        pubsub.close.assert_not_called()
        redis_client.close.assert_not_called()
    finally:
        finish_read.set()
        if closer.ident is None:
            bus.close()
        else:
            closer.join(timeout=2)
        listener.join(timeout=2)

    assert close_returned.is_set()
    assert not closer.is_alive()
    assert not listener.is_alive()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()
    bus.close()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


def test_close_from_listener_defers_connection_cleanup(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())
    connection_closed_during_read = []

    def read_message(**kwargs):
        bus.close()
        connection_closed_during_read.append(pubsub.close.called)

    pubsub.get_message.side_effect = read_message
    listener = Thread(target=bus.listen, daemon=True)
    listener.start()
    listener.join(timeout=2)

    assert not listener.is_alive()
    assert connection_closed_during_read == [False]
    bus.close()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


def test_close_before_listener_starts(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())
    bus.close()
    pubsub.get_message.side_effect = AssertionError("listener started after close")

    bus.listen()

    pubsub.get_message.assert_not_called()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


def test_stop_keeps_bus_available_for_a_new_subscription(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())
    pubsub.get_message.side_effect = lambda **kwargs: bus.stop()

    for _ in range(2):
        bus.subscribe("logos:test:restart", Mock())
        bus.listen()

    assert pubsub.get_message.call_count == 2
    assert pubsub.unsubscribe.call_count == 2
    pubsub.close.assert_not_called()
    redis_client.close.assert_not_called()
    bus.close()
    pubsub.close.assert_called_once_with()


def test_close_returns_on_timeout_and_defers_cleanup(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    read_started = Event()
    finish_read = Event()
    close_returned = Event()

    def read_message(**kwargs):
        read_started.set()
        assert finish_read.wait(timeout=5)

    pubsub.get_message.side_effect = read_message
    bus = EventBus(RedisConfig())
    listener = Thread(target=bus.listen, daemon=True)

    def close_bus():
        bus.close(timeout=0.05)
        close_returned.set()

    closer = Thread(target=close_bus, daemon=True)
    listener.start()
    try:
        assert read_started.wait(timeout=2)
        closer.start()
        assert close_returned.wait(timeout=1)
        assert listener.is_alive()
        pubsub.close.assert_not_called()
        redis_client.close.assert_not_called()
    finally:
        finish_read.set()
        if closer.ident is not None:
            closer.join(timeout=2)
        listener.join(timeout=2)
        bus.close()

    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


def test_close_rejects_late_publish(monkeypatch):
    redis_client = Mock()
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())
    bus.close()

    with pytest.raises(RuntimeError, match="closed"):
        bus.publish("logos:test:late", {})

    redis_client.publish.assert_not_called()
    bus.close()
    redis_client.close.assert_called_once_with()


@pytest.mark.parametrize("operation", ["publish", "subscribe"])
def test_close_defers_cleanup_while_operation_is_in_flight(monkeypatch, operation):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    operation_started = Event()
    finish_operation = Event()
    close_returned = Event()

    def blocked_call(*args, **kwargs):
        operation_started.set()
        assert finish_operation.wait(timeout=5)

    bus = EventBus(RedisConfig())
    if operation == "publish":
        redis_client.publish.side_effect = blocked_call
        worker = Thread(target=bus.publish, args=("logos:test:event", {}), daemon=True)
    else:
        pubsub.subscribe.side_effect = blocked_call
        worker = Thread(
            target=bus.subscribe, args=("logos:test:event", Mock()), daemon=True
        )

    def close_bus():
        bus.close(timeout=0.05)
        close_returned.set()

    closer = Thread(target=close_bus, daemon=True)
    worker.start()
    try:
        assert operation_started.wait(timeout=2)
        closer.start()
        assert close_returned.wait(timeout=1)
        pubsub.close.assert_not_called()
        redis_client.close.assert_not_called()
        with pytest.raises(RuntimeError, match="closed"):
            bus.publish("logos:test:late", {})
        with pytest.raises(RuntimeError, match="closed"):
            bus.subscribe("logos:test:late", Mock())
    finally:
        finish_operation.set()
        worker.join(timeout=2)
        if closer.ident is not None:
            closer.join(timeout=2)
        bus.close()

    assert not worker.is_alive()
    assert not closer.is_alive()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


def test_close_timeout_also_bounds_connection_cleanup(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    cleanup_started = Event()
    finish_cleanup = Event()
    close_returned = Event()

    def blocked_cleanup():
        cleanup_started.set()
        assert finish_cleanup.wait(timeout=5)

    pubsub.close.side_effect = blocked_cleanup
    bus = EventBus(RedisConfig())

    def close_bus():
        bus.close(timeout=0.05)
        close_returned.set()

    closer = Thread(target=close_bus, daemon=True)
    closer.start()
    try:
        assert cleanup_started.wait(timeout=2)
        assert close_returned.wait(timeout=1)
        redis_client.close.assert_not_called()
    finally:
        finish_cleanup.set()
        closer.join(timeout=2)
        bus.close()

    pubsub.unsubscribe.assert_not_called()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


def test_redis_disconnect_during_stop_does_not_escape_listener(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())
    pubsub.get_message.side_effect = lambda **kwargs: bus.stop()
    pubsub.unsubscribe.side_effect = redis.ConnectionError("Redis disconnected")

    bus.listen()
    bus.close()

    pubsub.unsubscribe.assert_called_once_with()
    pubsub.close.assert_called_once_with()
    redis_client.close.assert_called_once_with()


@pytest.mark.parametrize("stopping", [False, True])
def test_redis_read_errors_are_only_suppressed_during_shutdown(monkeypatch, stopping):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())

    def read_message(**kwargs):
        if stopping:
            bus.stop()
        raise redis.ConnectionError("Redis disconnected")

    pubsub.get_message.side_effect = read_message
    try:
        if stopping:
            bus.listen()
        else:
            with pytest.raises(redis.ConnectionError):
                bus.listen()
    finally:
        bus.close()


def test_stop_after_subscription_registration_unsubscribes_after_subscribe(monkeypatch):
    redis_client = Mock()
    pubsub = redis_client.pubsub.return_value
    monkeypatch.setattr("logos_events.event_bus.redis.from_url", lambda _: redis_client)
    bus = EventBus(RedisConfig())
    unsubscribed = Event()
    pubsub.unsubscribe.side_effect = unsubscribed.set
    lock = bus._state_lock
    subscriber = current_thread()
    stop_triggered = False

    class StopAfterRegistration:
        def __enter__(self):
            lock.acquire()

        def __exit__(self, *exc):
            nonlocal stop_triggered
            should_stop = (
                not stop_triggered
                and current_thread() is subscriber
                and subscriber in bus._active_operations
            )
            lock.release()
            if should_stop:
                stop_triggered = True
                bus.stop()

    # Force stop between releasing the subscription's state lock and sending
    # SUBSCRIBE. The pending unsubscription must apply to that new subscription.
    monkeypatch.setattr(bus, "_state_lock", StopAfterRegistration())
    try:
        bus.subscribe("logos:test:stop-during-subscribe", Mock())
        assert stop_triggered
        assert unsubscribed.wait(timeout=2)
        assert [call[0] for call in pubsub.mock_calls] == ["subscribe", "unsubscribe"]
    finally:
        bus.close()
