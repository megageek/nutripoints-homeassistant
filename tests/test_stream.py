"""Test Nutri Points SSE refresh and recovery behavior."""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.nutri_points.api import (
    NutriPointsApiClient,
    NutriPointsApiError,
    NutriPointsIdentityMismatchError,
)
from custom_components.nutri_points.coordinator import NutriPointsEventStreamListener


async def test_sse_socket_timeout_is_a_reconnectable_error() -> None:
    """Ignore heartbeat comments and close the response after read inactivity."""

    async def lines():
        yield b": keepalive\n"
        yield b"\n"
        yield b"event: readiness_changed\n"
        yield b"data: {}\n"
        yield b"\n"
        raise TimeoutError

    session = MagicMock()
    context = session.request.return_value
    response = MagicMock()
    context.__aenter__.return_value = response
    response.status = 200
    response.content = lines()
    client = NutriPointsApiClient(session=session, base_url="http://nutri.local", api_key="test")

    stream = client.async_stream_home_assistant_events(last_event_id=42)
    assert await anext(stream) == (None, "readiness_changed", {})
    with pytest.raises(NutriPointsApiError, match="SSE stream read timed out"):
        await anext(stream)

    options = session.request.call_args.kwargs
    assert options["timeout"].sock_read == 45
    assert options["timeout"].total is None
    assert options["headers"]["Last-Event-ID"] == "42"
    context.__aexit__.assert_awaited_once()


class FakeCoordinator:
    """Record stream lifecycle calls."""

    def __init__(self) -> None:
        self.connected = 0
        self.events = 0
        self.failures: list[str] = []
        self.stopped = 0

    def mark_stream_connecting(self) -> None:
        return None

    def mark_stream_connected(self) -> None:
        self.connected += 1

    def mark_stream_event(self) -> None:
        self.events += 1

    def mark_stream_backoff(self, _error: str) -> None:
        return None

    def mark_stream_stopped(self) -> None:
        self.stopped += 1

    def record_stream_success(self) -> None:
        return None

    def record_stream_failure(self, exc: Exception) -> None:
        self.failures.append(str(exc))


async def test_stream_refreshes_on_connect_and_known_events() -> None:
    """Connect and all documented trigger events request fresh coordinator data."""
    refreshed = asyncio.Event()
    refresh = AsyncMock()
    coordinator = FakeCoordinator()

    class Api:
        async def async_stream_home_assistant_events(self, *, on_connect=None, last_event_id=None):
            await on_connect()
            for event in ("readiness_changed", "weight_overview_changed", "unknown"):
                yield None, event, {}
            refreshed.set()

    listener = NutriPointsEventStreamListener(
        api_client=Api(),
        coordinator=coordinator,
        on_day_status_changed=refresh,
        logger=logging.getLogger(__name__),
    )
    listener.start()
    await asyncio.wait_for(refreshed.wait(), timeout=1)
    await listener.stop()

    assert refresh.await_count == 3
    assert coordinator.connected == 1
    assert coordinator.events == 2
    assert coordinator.stopped == 1


async def test_stream_records_api_failure_before_reconnect(monkeypatch) -> None:
    """Transport errors activate polling fallback before the next connection attempt."""
    monkeypatch.setattr("custom_components.nutri_points.coordinator.stream.SSE_RECONNECT_MIN_SECONDS", 0.0)
    monkeypatch.setattr("custom_components.nutri_points.coordinator.stream.SSE_RECONNECT_MAX_SECONDS", 0.0)
    monkeypatch.setattr("custom_components.nutri_points.coordinator.stream.SSE_RECONNECT_JITTER_SECONDS", 0.0)
    refreshed = asyncio.Event()
    coordinator = FakeCoordinator()

    class Api:
        calls = 0

        async def async_stream_home_assistant_events(self, *, on_connect=None, last_event_id=None):
            self.calls += 1
            if self.calls == 1:
                await on_connect()
                yield "42", "unknown", {}
                raise NutriPointsApiError("Nutri Points SSE stream read timed out.")
            assert last_event_id == 42
            await on_connect()
            refreshed.set()
            if False:
                yield None, "day_status_changed", {}

    listener = NutriPointsEventStreamListener(
        api_client=Api(),
        coordinator=coordinator,
        on_day_status_changed=AsyncMock(),
        logger=logging.getLogger(__name__),
    )
    listener.start()
    await asyncio.wait_for(refreshed.wait(), timeout=1)
    await listener.stop()

    assert coordinator.failures == ["Nutri Points SSE stream read timed out."]
    assert coordinator.connected == 2


async def test_stream_stops_on_server_identity_mismatch() -> None:
    """SSE does not connect when runtime metadata identifies a replacement server."""
    expected_uuid = "8f13a050-cc4c-4f89-aaf8-5badb51cbf5d"
    observed_uuid = "9d4245b1-80e2-4eb5-b174-e20795f3f2e7"
    coordinator = FakeCoordinator()
    guard = AsyncMock()
    guard.mismatch = None
    handled = asyncio.Event()
    guard.async_handle_mismatch.side_effect = lambda _exc: handled.set()
    api = AsyncMock()
    api.async_validate_identity.side_effect = NutriPointsIdentityMismatchError(
        expected_uuid,
        observed_uuid,
    )
    listener = NutriPointsEventStreamListener(
        api_client=api,
        coordinator=coordinator,
        on_day_status_changed=AsyncMock(),
        logger=logging.getLogger(__name__),
        expected_server_uuid=expected_uuid,
        identity_guard=guard,
    )

    listener.start()
    await asyncio.wait_for(handled.wait(), timeout=1)
    await listener.stop()

    guard.async_handle_mismatch.assert_awaited_once()
    api.async_stream_home_assistant_events.assert_not_called()
