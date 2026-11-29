"""Refresh button tests."""

from __future__ import annotations

from custom_components.pollen.const import OPEN_METEO_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from .conftest import build_payload, enable_entity


async def test_button_is_disabled_by_default(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass).async_get("button.pollen_refresh")
    assert reg is not None
    assert reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get("button.pollen_refresh") is None


async def test_press_requests_a_refresh_even_after_a_failed_poll(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    mock_config_entry.add_to_hass(hass)
    entity_id = enable_entity(hass, mock_config_entry, "button", "refresh")
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = mock_config_entry.runtime_data

    aioclient_mock.clear_requests()
    aioclient_mock.get(OPEN_METEO_URL, status=500, text="x")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert not coordinator.last_update_success
    # Pressable (not unavailable) exactly when a refresh helps.
    assert hass.states.get(entity_id).state != "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert coordinator.last_update_success
