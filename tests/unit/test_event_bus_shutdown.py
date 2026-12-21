"""EventBus lifecycle regressions without a running Redis server."""

from threading import Event, Thread
from unittest.mock import Mock

import pytest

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
