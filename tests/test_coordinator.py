"""Coordinator behaviour: success, failure, last_error and recovery."""

from __future__ import annotations

import pytest
from custom_components.pollen.const import OPEN_METEO_URL
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from .conftest import build_payload, enable_entity


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_success_populates_snapshot(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data
    assert coordinator.last_update_success
    assert coordinator.last_error is None
    assert coordinator.data.overall_level_label == "low"
    assert coordinator.latitude == pytest.approx(52.520008)


async def test_failure_sets_sanitized_last_error_and_recovers(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data

    aioclient_mock.clear_requests()
    aioclient_mock.get(OPEN_METEO_URL, status=502, text="<html>upstream</html>")
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert coordinator.last_error == "Open-Meteo returned HTTP 502"
    assert "upstream" not in coordinator.last_error

    aioclient_mock.clear_requests()
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    # Documented: last_error persists after recovery.
    assert coordinator.last_error == "Open-Meteo returned HTTP 502"


async def test_consecutive_failures_refresh_last_error_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    mock_config_entry.add_to_hass(hass)
    entity_id = enable_entity(hass, mock_config_entry, "sensor", "last_error")
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = mock_config_entry.runtime_data

    for status in (502, 503):
        aioclient_mock.clear_requests()
        aioclient_mock.get(OPEN_METEO_URL, status=status, text="x")
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == f"Open-Meteo returned HTTP {status}"


async def test_first_refresh_failure_retries_setup(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, status=500, text="boom")
    mock_config_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
