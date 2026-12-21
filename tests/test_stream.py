"""Test Nutri Points SSE refresh and recovery behavior."""

from __future__ import annotations

import asyncio
from importlib.resources import files
import json
import logging
from unittest.mock import AsyncMock, MagicMock

import nutripoints_api_contract
import pytest

from custom_components.nutri_points.api import (
    NutriPointsApiClient,
    NutriPointsApiError,
    NutriPointsIdentityMismatchError,
)
from custom_components.nutri_points.const import automation_event_signal
from custom_components.nutri_points.coordinator import NutriPointsEventStreamListener
from custom_components.nutri_points.weighing_sessions import (
    NutriPointsWeighingSessionError,
    NutriPointsWeighingSessionManager,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect


async def test_write_reuses_mutation_headers_after_response_loss(monkeypatch) -> None:
    """An ambiguous write failure retries the same logical action."""
    monkeypatch.setattr("custom_components.nutri_points.api.client.asyncio.sleep", AsyncMock())
    session = MagicMock()
    first = MagicMock()
    first.__aenter__.side_effect = TimeoutError
    second = MagicMock()
    response = second.__aenter__.return_value
    response.status = 200
    response.content_type = "application/json"
    response.json = AsyncMock(return_value={"points": 2})
    session.request.side_effect = [first, second]
    client = NutriPointsApiClient(session=session, base_url="http://nutri.local", api_key="test")

    assert await client.async_log_activity(kcal=120) == {"points": 2}
    original, retry = session.request.call_args_list
    assert original.kwargs["json"] == retry.kwargs["json"]
    assert original.kwargs["headers"] == retry.kwargs["headers"]
    assert original.kwargs["headers"]["Idempotency-Key"] == retry.kwargs["headers"]["X-Client-Mutation-Id"]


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

    activity = MagicMock()
    stream = client.async_stream_home_assistant_events(last_event_id=42, on_activity=activity)
    assert await anext(stream) == (None, "readiness_changed", {})
    assert activity.call_count == 5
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
        async def async_stream_home_assistant_events(self, *, on_connect=None, on_activity=None, last_event_id=None):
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

        async def async_stream_home_assistant_events(self, *, on_connect=None, on_activity=None, last_event_id=None):
            self.calls += 1
            if self.calls == 1:
                await on_connect()
                yield "42", "unknown", {}
                raise NutriPointsApiError("Nutri Points SSE stream read timed out.")
            assert last_event_id == 42
            await on_connect()
            refreshed.set()
            await asyncio.Event().wait()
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


async def test_weighing_session_ended_survives_reconnect_replay(hass: HomeAssistant, monkeypatch) -> None:
    """A published ended event is dispatched, and replaying it leaves the same final state."""
    for name in ("MIN_SECONDS", "MAX_SECONDS", "JITTER_SECONDS"):
        monkeypatch.setattr(f"custom_components.nutri_points.coordinator.stream.SSE_RECONNECT_{name}", 0.0)
    fixture = files(nutripoints_api_contract).joinpath(
        "data/generations/stable-rw-v21/home_assistant/sse-events.ndjson"
    )
    published = [json.loads(line) for line in fixture.read_text(encoding="utf-8").splitlines()]
    ended = next(event["data"] for event in published if event["event"] == "food_weighing_session_ended")
    v10 = files(nutripoints_api_contract).joinpath("data/generations/stable-rw-v10/home_assistant/sse-events.ndjson")
    started = next(
        event["data"]
        for event in map(json.loads, v10.read_text(encoding="utf-8").splitlines())
        if event["event"] == "food_weighing_session_started"
    )
    started = {**started, "expires_at": "2099-07-25T12:18:00Z"}
    assert started["id"] == ended["session_id"]
    replayed = asyncio.Event()
    cursors: list[int | None] = []

    class Api:
        async def async_stream_home_assistant_events(self, *, on_connect=None, on_activity=None, last_event_id=None):
            cursors.append(last_event_id)
            await on_connect()
            if len(cursors) == 1:
                yield "104", "food_weighing_session_started", started
                yield "105", "food_weighing_session_ended", ended
                raise NutriPointsApiError("Nutri Points SSE stream read timed out.")
            yield "105", "food_weighing_session_ended", ended
            yield "106", "food_weighing_session_ended", {"session_id": ended["session_id"], "status": "unknown"}
            replayed.set()
            await asyncio.Event().wait()

    manager = NutriPointsWeighingSessionManager(hass, "entry-1", AsyncMock())
    received: list[tuple[str, dict]] = []

    @callback
    def record(event_name: str, payload: dict) -> None:
        received.append((event_name, payload))

    remove = async_dispatcher_connect(hass, automation_event_signal("entry-1"), record)
    listener = NutriPointsEventStreamListener(
        api_client=Api(),
        coordinator=FakeCoordinator(),
        on_day_status_changed=AsyncMock(),
        logger=logging.getLogger(__name__),
        hass=hass,
        entry_id="entry-1",
        on_weighing_session_started=manager.async_handle_started,
        on_weighing_session_ended=manager.async_handle_ended,
    )
    listener.start()
    await asyncio.wait_for(replayed.wait(), timeout=1)
    await listener.stop()
    await hass.async_block_till_done()
    remove()

    assert cursors == [None, 105]
    assert [name for name, _ in received] == [
        "food_weighing_session_started",
        "food_weighing_session_ended",
        "food_weighing_session_ended",
    ]
    assert received[-1][1] == ended
    with pytest.raises(NutriPointsWeighingSessionError, match="is cancelled"):
        manager.session(ended["session_id"])


async def test_recipe_measurement_target_resumes_after_reconnect(hass: HomeAssistant, monkeypatch) -> None:
    """A target published while disconnected is delivered unchanged from the saved cursor."""
    for name in ("MIN_SECONDS", "MAX_SECONDS", "JITTER_SECONDS"):
        monkeypatch.setattr(f"custom_components.nutri_points.coordinator.stream.SSE_RECONNECT_{name}", 0.0)
    fixture = files(nutripoints_api_contract).joinpath(
        "data/generations/stable-rw-v22/home_assistant/sse-events.ndjson"
    )
    published = [json.loads(line) for line in fixture.read_text(encoding="utf-8").splitlines()]
    target = next(event for event in published if event["event"] == "recipe_ingredient_measurement_target_requested")
    delivered = asyncio.Event()
    cursors: list[int | None] = []

    class Api:
        async def async_stream_home_assistant_events(self, *, on_connect=None, on_activity=None, last_event_id=None):
            cursors.append(last_event_id)
            await on_connect()
            if len(cursors) == 1:
                yield "105", "unknown", {}
                raise NutriPointsApiError("Nutri Points SSE stream read timed out.")
            yield target["id"], target["event"], target["data"]
            delivered.set()
            await asyncio.Event().wait()

    received: list[tuple[str, dict]] = []

    @callback
    def record(event_name: str, payload: dict) -> None:
        received.append((event_name, payload))

    remove = async_dispatcher_connect(hass, automation_event_signal("entry-1"), record)
    listener = NutriPointsEventStreamListener(
        api_client=Api(),
        coordinator=FakeCoordinator(),
        on_day_status_changed=AsyncMock(),
        logger=logging.getLogger(__name__),
        hass=hass,
        entry_id="entry-1",
    )
    listener.start()
    await asyncio.wait_for(delivered.wait(), timeout=1)
    await listener.stop()
    remove()

    assert cursors == [None, 105]
    assert received == [(target["event"], target["data"])]
