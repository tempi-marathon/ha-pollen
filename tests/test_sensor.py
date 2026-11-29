"""Sensor entity tests (live state, attributes, recorder exclusion)."""

from __future__ import annotations

import pytest
from custom_components.pollen.const import OPEN_METEO_URL
from custom_components.pollen.sensor import (
    PollenDataTimeSensor,
    PollenLastErrorSensor,
    PollenLastFetchSensor,
    PollenOverallSensor,
    PollenSpeciesSensor,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from .conftest import build_payload, enable_entity

FORECAST_ATTRIBUTES = frozenset({"forecast_hourly", "forecast_daily"})


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("entity_id", ["sensor.pollen_birch", "sensor.pollen_overall"])
async def test_live_state_keeps_forecast_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
    entity_id: str,
) -> None:
    await _setup(hass, mock_config_entry)
    state = hass.states.get(entity_id)
    assert state is not None
    assert len(state.attributes["forecast_hourly"]) == 96
    assert len(state.attributes["forecast_daily"]) == 4
    assert state.attributes["attribution"]


@pytest.mark.parametrize("cls", [PollenSpeciesSensor, PollenOverallSensor])
def test_forecast_attributes_are_not_recorded(cls: type) -> None:
    assert cls._unrecorded_attributes >= FORECAST_ATTRIBUTES


@pytest.mark.parametrize(
    "cls", [PollenLastFetchSensor, PollenDataTimeSensor, PollenLastErrorSensor]
)
def test_diagnostic_sensors_do_not_exclude_attributes(cls: type) -> None:
    assert not (cls._unrecorded_attributes & FORECAST_ATTRIBUTES)


async def test_overall_sensor_state_and_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    state = hass.states.get("sensor.pollen_overall")
    assert state is not None
    assert state.state == "low"
    assert state.attributes["options"] == ["none", "low", "medium", "high"]
    assert state.attributes["level"] == 1
    assert state.attributes["level_label"] == "low"
    assert state.attributes["level_localized"] == "Low"
    assert state.attributes["dominant_species"] == "birch"
    assert state.attributes["dominant_species_localized"] == "Birch"
    assert state.attributes["provider"] == "open_meteo"
    assert state.attributes["species"] == "overall"
    assert state.attributes["unit"] == "level"


async def test_species_sensor_value_unit_and_attributes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    state = hass.states.get("sensor.pollen_birch")
    assert state is not None
    assert state.state == "25.0"
    assert state.attributes["unit_of_measurement"] == "grains/m³"
    assert state.attributes["species"] == "birch"
    assert state.attributes["level_label"] == "low"
    assert state.attributes["unit"] == "grains_m3"


async def test_diagnostic_sensors_disabled_by_default(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    for entity_id in (
        "sensor.pollen_last_fetch",
        "sensor.pollen_data_time",
        "sensor.pollen_last_error",
    ):
        assert hass.states.get(entity_id) is None
        reg = er.async_get(hass).async_get(entity_id)
        assert reg is not None
        assert reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert reg.entity_category is EntityCategory.DIAGNOSTIC


async def test_diagnostic_sensors_stay_available_during_failed_poll(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    mock_config_entry.add_to_hass(hass)
    ids = {
        key: enable_entity(hass, mock_config_entry, "sensor", key)
        for key in ("last_fetch", "data_time", "last_error")
    }
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(ids["last_error"]).state == "unknown"
    # 10:00 local at +01:00 -> 09:00 UTC
    assert hass.states.get(ids["data_time"]).state == "2026-11-29T09:00:00+00:00"
    assert hass.states.get(ids["last_fetch"]).state not in ("unknown", "unavailable")

    aioclient_mock.clear_requests()
    aioclient_mock.get(OPEN_METEO_URL, status=500, text="x")
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.pollen_birch").state == "unavailable"
    assert hass.states.get(ids["last_error"]).state == "Open-Meteo returned HTTP 500"
    assert hass.states.get(ids["data_time"]).state == "2026-11-29T09:00:00+00:00"
    assert hass.states.get(ids["last_fetch"]).state not in ("unknown", "unavailable")
    attrs = hass.states.get(ids["last_fetch"]).attributes
    assert attrs["provider"] == "open_meteo"
    assert attrs["in_coverage"] is True
