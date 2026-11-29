"""Config flow tests against a real Home Assistant instance (harness)."""

from __future__ import annotations

from typing import Any

import pytest
from custom_components.pollen.const import (
    CONF_LANGUAGE,
    DOMAIN,
    LANGUAGE_NAMES,
    OPEN_METEO_URL,
)
from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from .conftest import build_payload

USER_INPUT = {CONF_NAME: "Home", CONF_LATITUDE: 52.520008, CONF_LONGITUDE: 13.404954}


async def _start(hass: HomeAssistant) -> dict[str, Any]:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return result


async def test_user_flow_creates_entry_with_full_precision(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home"
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == "52.5200_13.4050"


@pytest.mark.parametrize(
    ("mock_kwargs", "error"),
    [
        ({"text": "<html>captive portal</html>"}, "cannot_connect"),
        ({"status": 503, "text": "down"}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        (
            {
                "json": build_payload(
                    current={}, hourly={}
                )  # no pollen values at all: out of CAMS coverage
            },
            "out_of_coverage",
        ),
    ],
)
async def test_user_flow_shows_error_instead_of_crashing(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict[str, Any],
    error: str,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, **mock_kwargs)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_user_flow_aborts_for_duplicate_location(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    mock_config_entry.add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_nearby_locations_stay_distinct_entries(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Rounding for the provider request must not merge nearby locations."""
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    for lat, lon in ((52.5201, 13.4049), (52.5204, 13.4051)):
        result = await _start(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_NAME: "Spot", CONF_LATITUDE: lat, CONF_LONGITUDE: lon},
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
    entries = hass.config_entries.async_entries(DOMAIN)
    assert sorted(e.unique_id for e in entries) == [
        "52.5201_13.4049",
        "52.5204_13.4051",
    ]


# --- options flow ------------------------------------------------------------


async def test_options_flow_lists_follow_and_all_languages(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    selector = result["data_schema"].schema[CONF_LANGUAGE]
    values = [option["value"] for option in selector.config["options"]]
    assert values == ["follow", *LANGUAGE_NAMES]
    assert result["data_schema"]({}) == {CONF_LANGUAGE: "follow"}


async def test_options_flow_saves_selected_language(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_LANGUAGE: "cs"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options == {CONF_LANGUAGE: "cs"}


async def test_options_flow_rejects_unsupported_language(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_LANGUAGE: "de"}
        )


async def test_options_flow_falls_back_to_follow_for_stale_stored_value(
    hass: HomeAssistant,
    mock_provider: AiohttpClientMocker,
) -> None:
    """Regression: a no-longer-shipped stored language must not break the form."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={CONF_NAME: "P", CONF_LATITUDE: 52.52, CONF_LONGITUDE: 13.4},
        options={CONF_LANGUAGE: "de"},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["data_schema"]({}) == {CONF_LANGUAGE: "follow"}
