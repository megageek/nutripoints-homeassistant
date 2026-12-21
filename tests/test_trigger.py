"""Test durable Nutri Points automation triggers."""

from __future__ import annotations

import asyncio
from importlib.resources import files
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import nutripoints_api_contract
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events
import voluptuous as vol

from custom_components.nutri_points.api import NutriPointsApiClient
from custom_components.nutri_points.const import CONF_API_KEY, CONF_BASE_URL, DOMAIN, automation_event_signal
from custom_components.nutri_points.coordinator import NutriPointsEventStreamListener
from custom_components.nutri_points.trigger import (
    FoodLoggedTrigger,
    FoodWeighingSessionEndedTrigger,
    FoodWeighingSessionStartedTrigger,
    RecipeIngredientMeasurementTargetTrigger,
    RecipePrintRequestedTrigger,
    WeighInSummaryTrigger,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_OPTIONS
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.trigger import TriggerConfig
from homeassistant.setup import async_setup_component


async def test_food_trigger_filters_and_exposes_event_payload(hass) -> None:
    """Matching events are passed directly into Home Assistant trigger data."""
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(automation_events_supported=True),
    )
    hass.config_entries.async_get_entry = Mock(return_value=entry)
    options = {"entry_id": "entry-1", "trigger_action": "food_item_logged", "meal_type": "lunch"}
    validated = await FoodLoggedTrigger.async_validate_config(hass, {CONF_OPTIONS: options})
    trigger = FoodLoggedTrigger(hass, TriggerConfig(key="food_logged", options=validated[CONF_OPTIONS]))
    received = asyncio.Event()
    runner = Mock(side_effect=lambda *_args: received.set())
    remove = await trigger.async_attach_runner(runner)

    async_dispatcher_send(
        hass,
        automation_event_signal("entry-1"),
        "meal_food_logged",
        {"event_id": 42, "trigger_action": "food_item_logged", "meal_type": "lunch"},
    )
    await asyncio.wait_for(received.wait(), timeout=1)
    remove()

    assert runner.call_args.args[0]["event_id"] == 42


async def test_food_trigger_ignores_v11_food_log_estimate_provenance(hass) -> None:
    """Optional v11 estimate metadata does not affect food-log trigger matching."""
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(automation_events_supported=True),
    )
    hass.config_entries.async_get_entry = Mock(return_value=entry)
    options = {"entry_id": "entry-1", "trigger_action": "food_log_created", "meal_type": "lunch"}
    validated = await FoodLoggedTrigger.async_validate_config(hass, {CONF_OPTIONS: options})
    trigger = FoodLoggedTrigger(hass, TriggerConfig(key="food_logged", options=validated[CONF_OPTIONS]))
    received = asyncio.Event()
    runner = Mock(side_effect=lambda *_args: received.set())
    remove = await trigger.async_attach_runner(runner)
    payload = {
        "event_id": 101,
        "trigger_action": "food_log_created",
        "meal_type": "lunch",
        "created_entries": [
            {
                "nutrition_source": "llm_estimate",
                "estimate_confidence": "low",
                "estimate_calories_low_kcal": 1250,
                "estimate_calories_high_kcal": 1850,
                "estimate_original_description": "Chicken curry, rice, and naan",
            }
        ],
    }

    async_dispatcher_send(hass, automation_event_signal("entry-1"), "meal_food_logged", payload)
    await asyncio.wait_for(received.wait(), timeout=1)
    remove()

    assert runner.call_args.args[0]["event_id"] == 101


async def test_trigger_rejects_server_without_capability(hass) -> None:
    """Triggers cannot attach to older contract generations."""
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(automation_events_supported=False),
    )
    hass.config_entries.async_get_entry = Mock(return_value=entry)

    with pytest.raises(vol.Invalid, match="does not advertise"):
        await FoodLoggedTrigger.async_validate_config(hass, {CONF_OPTIONS: {"entry_id": "entry-1"}})


async def test_weighing_trigger_exposes_calculation_descriptor(hass) -> None:
    """Weighing triggers pass immutable calculation data to device automations."""
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(
            automation_events_supported=True,
            weighing_sessions_supported=True,
        ),
    )
    hass.config_entries.async_get_entry = Mock(return_value=entry)
    options = {"entry_id": "entry-1", "meal_type": "breakfast"}
    validated = await FoodWeighingSessionStartedTrigger.async_validate_config(hass, {CONF_OPTIONS: options})
    trigger = FoodWeighingSessionStartedTrigger(
        hass,
        TriggerConfig(key="food_weighing_session_started", options=validated[CONF_OPTIONS]),
    )
    received = asyncio.Event()
    runner = Mock(side_effect=lambda *_args: received.set())
    remove = await trigger.async_attach_runner(runner)
    payload = {
        "id": "session-1",
        "meal_type": "breakfast",
        "nutrition_per_100g": {"protein_g": 12.5},
        "points_calculation": {"version": "food_points_macros_v1", "rounding": "half_up"},
    }

    async_dispatcher_send(
        hass,
        automation_event_signal("entry-1"),
        "food_weighing_session_started",
        payload,
    )
    await asyncio.wait_for(received.wait(), timeout=1)
    remove()

    assert runner.call_args.args[0] == payload


async def test_weigh_in_summary_trigger_exposes_total_weight_lost(hass) -> None:
    """Weigh-in summaries preserve the v8 total weight lost value."""
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(automation_events_supported=True),
    )
    hass.config_entries.async_get_entry = Mock(return_value=entry)
    options = {"entry_id": "entry-1", "trigger_action": "weight_log_created"}
    validated = await WeighInSummaryTrigger.async_validate_config(hass, {CONF_OPTIONS: options})
    trigger = WeighInSummaryTrigger(
        hass,
        TriggerConfig(key="weigh_in_summary_generated", options=validated[CONF_OPTIONS]),
    )
    received = asyncio.Event()
    runner = Mock(side_effect=lambda *_args: received.set())
    remove = await trigger.async_attach_runner(runner)
    payload = {
        "event_id": 43,
        "trigger_action": "weight_log_created",
        "summary": {"total_weight_lost_kg": 12.4},
    }

    async_dispatcher_send(
        hass,
        automation_event_signal("entry-1"),
        "weigh_in_summary_generated",
        payload,
    )
    await asyncio.wait_for(received.wait(), timeout=1)
    remove()

    assert runner.call_args.args[0]["summary"]["total_weight_lost_kg"] == 12.4


async def test_recipe_print_trigger_preserves_destination_and_recipe(hass) -> None:
    """Recipe print triggers expose the complete v10 payload without normalization."""
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(automation_events_supported=True),
    )
    hass.config_entries.async_get_entry = Mock(return_value=entry)
    options = {"entry_id": "entry-1"}
    validated = await RecipePrintRequestedTrigger.async_validate_config(hass, {CONF_OPTIONS: options})
    trigger = RecipePrintRequestedTrigger(
        hass,
        TriggerConfig(key="recipe_print_requested", options=validated[CONF_OPTIONS]),
    )
    received = asyncio.Event()
    runner = Mock(side_effect=lambda *_args: received.set())
    remove = await trigger.async_attach_runner(runner)
    fixture = files(nutripoints_api_contract).joinpath(
        "data/generations/stable-rw-v10/home_assistant/sse-events.ndjson"
    )
    events = [json.loads(line) for line in fixture.read_text(encoding="utf-8").splitlines()]
    payload = next(event["data"] for event in events if event["event"] == "recipe_print_requested")

    async_dispatcher_send(
        hass,
        automation_event_signal("entry-1"),
        "recipe_print_requested",
        payload,
    )
    await asyncio.wait_for(received.wait(), timeout=1)
    remove()

    assert runner.call_args.args[0] is payload
    assert payload["destination"] == {"name": "Kitchen Receipt", "key": "kitchen_receipt"}
    assert runner.call_args.args[0]["recipe"] == payload["recipe"]


@pytest.mark.parametrize("status", ["cancelled", "completed", "expired"])
async def test_weighing_session_ended_automation_exposes_session_and_status(hass, status: str) -> None:
    """An automation receives the session identifier and each final status."""
    entry = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED)
    entry.runtime_data = SimpleNamespace(weighing_session_ended_supported=True)
    entry.add_to_hass(hass)
    events = async_capture_events(hass, "scale_session_ended")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "triggers": {
                    "trigger": "nutri_points.food_weighing_session_ended",
                    "options": {"entry_id": entry.entry_id},
                },
                "actions": {
                    "event": "scale_session_ended",
                    "event_data": {
                        "session_id": "{{ trigger.session_id }}",
                        "status": "{{ trigger.status }}",
                    },
                },
            }
        },
    )
    await hass.async_block_till_done()

    async_dispatcher_send(
        hass,
        automation_event_signal(entry.entry_id),
        "food_weighing_session_ended",
        {"event_id": 105, "session_id": "session-1", "status": status},
    )
    await hass.async_block_till_done()

    assert [event.data for event in events] == [{"session_id": "session-1", "status": status}]


@pytest.mark.parametrize(
    ("supported", "options", "message"),
    [
        (False, {}, "does not advertise"),
        (True, {"meal_type": "lunch"}, "extra keys not allowed"),
    ],
)
async def test_weighing_session_ended_trigger_rejects_unusable_config(
    hass, supported: bool, options: dict[str, str], message: str
) -> None:
    """Servers without the event and filters it cannot match are rejected."""
    entry = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED)
    entry.runtime_data = SimpleNamespace(
        weighing_sessions_supported=True,
        weighing_session_ended_supported=supported,
    )
    entry.add_to_hass(hass)

    with pytest.raises(vol.Invalid, match=message):
        await FoodWeighingSessionEndedTrigger.async_validate_config(
            hass, {CONF_OPTIONS: {"entry_id": entry.entry_id, **options}}
        )


@pytest.mark.parametrize(
    ("generation", "ended_supported", "target_supported"),
    [("stable-rw-v20", False, False), ("stable-rw-v21", True, False), ("stable-rw-v22", True, True)],
)
async def test_setup_enables_triggers_by_contract_generation(
    hass, generation: str, ended_supported: bool, target_supported: bool
) -> None:
    """Setup enables each trigger only for generations that publish its event."""
    runtime = nutripoints_api_contract.load_json(generation, "home_assistant/fixtures.json")["runtime"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        minor_version=2,
        unique_id=runtime["server_uuid"],
        data={CONF_BASE_URL: "http://nutri.local", CONF_API_KEY: "npk_test"},
    )
    entry.add_to_hass(hass)
    with (
        patch("custom_components.nutri_points.async_get_clientsession", return_value=Mock()),
        patch.object(NutriPointsApiClient, "async_validate_runtime", new=AsyncMock(return_value=runtime)),
        patch.object(NutriPointsApiClient, "async_get_today_status", new=AsyncMock(return_value={"status": "ready"})),
        patch.object(NutriPointsApiClient, "async_get_weight_overview", new=AsyncMock(return_value={})),
        patch.object(NutriPointsApiClient, "async_get_today_readiness", new=AsyncMock(return_value={})),
        patch.object(NutriPointsEventStreamListener, "start"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    config = {CONF_OPTIONS: {"entry_id": entry.entry_id}}

    assert await FoodWeighingSessionStartedTrigger.async_validate_config(hass, config)
    for trigger, supported in (
        (FoodWeighingSessionEndedTrigger, ended_supported),
        (RecipeIngredientMeasurementTargetTrigger, target_supported),
    ):
        if supported:
            assert await trigger.async_validate_config(hass, config)
        else:
            with pytest.raises(vol.Invalid, match="does not advertise"):
                await trigger.async_validate_config(hass, config)


@pytest.mark.parametrize(
    ("options", "measurement_type", "fires"),
    [
        ({}, "weight", True),
        ({}, "volume", True),
        ({"measurement_type": "weight"}, "weight", True),
        ({"measurement_type": "weight"}, "volume", False),
        ({"measurement_type": "volume"}, "volume", True),
    ],
)
async def test_recipe_measurement_target_automation_forwards_snapshots(
    hass, options: dict[str, str], measurement_type: str, fires: bool
) -> None:
    """Automations receive the server snapshots and can select one measurement type."""
    entry = MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.LOADED)
    entry.runtime_data = SimpleNamespace(recipe_measurement_targets_supported=True)
    entry.add_to_hass(hass)
    payload = nutripoints_api_contract.load_json("stable-rw-v22", "home_assistant/fixtures.json")[
        "recipe_ingredient_measurement_target_requested"
    ]
    if measurement_type == "volume":
        payload = {**payload, "measurement": {"measurement_type": "volume", "value": 250.0, "unit": "ml"}}
    events = async_capture_events(hass, "scale_target")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "triggers": {
                    "trigger": "nutri_points.recipe_ingredient_measurement_target_requested",
                    "options": {"entry_id": entry.entry_id, **options},
                },
                "actions": {
                    "event": "scale_target",
                    "event_data": {
                        "recipe": "{{ trigger.recipe }}",
                        "ingredient": "{{ trigger.ingredient }}",
                        "measurement": "{{ trigger.measurement }}",
                    },
                },
            }
        },
    )
    await hass.async_block_till_done()

    async_dispatcher_send(
        hass, automation_event_signal(entry.entry_id), "recipe_ingredient_measurement_target_requested", payload
    )
    await hass.async_block_till_done()

    expected = {key: payload[key] for key in ("recipe", "ingredient", "measurement")}
    assert [event.data for event in events] == ([expected] if fires else [])
