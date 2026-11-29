"""Per-integration display language: names change, entity IDs do not."""

from __future__ import annotations

from custom_components.pollen.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _entry(options: dict[str, str]) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
        entry_id="01JTESTPOLLENENTRY0000000",
        unique_id="52.5200_13.4050",
        data={"name": "Pollen", "latitude": 52.520008, "longitude": 13.404954},
        options=options,
    )


async def test_follow_uses_home_assistant_language(
    hass: HomeAssistant, mock_provider: AiohttpClientMocker
) -> None:
    await _setup(hass, _entry({}))
    assert hass.states.get("sensor.pollen_birch").attributes["friendly_name"] == (
        "Pollen Birch"
    )
    overall = hass.states.get("sensor.pollen_overall").attributes
    assert overall["level_localized"] == "Low"


async def test_explicit_language_changes_names_not_entity_ids(
    hass: HomeAssistant, mock_provider: AiohttpClientMocker
) -> None:
    await _setup(hass, _entry({"language": "cs"}))

    birch = hass.states.get("sensor.pollen_birch")  # entity ID unchanged
    assert birch is not None
    assert birch.attributes["friendly_name"] == "Pollen Bříza"
    overall = hass.states.get("sensor.pollen_overall").attributes
    assert overall["level_localized"] == "Nízké"
    assert overall["dominant_species_localized"] == "Bříza"
    # Attribute contract values stay language-neutral.
    assert overall["level_label"] == "low"
    assert overall["dominant_species"] == "birch"


async def test_name_customised_in_registry_wins_over_language(
    hass: HomeAssistant, mock_provider: AiohttpClientMocker
) -> None:
    entry = _entry({"language": "cs"})
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_birch",
        config_entry=entry,
        suggested_object_id="pollen_birch",
        translation_key="birch",
    )
    er.async_get(hass).async_update_entity("sensor.pollen_birch", name="My tree")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert (
        "My tree" in hass.states.get("sensor.pollen_birch").attributes["friendly_name"]
    )
    assert (
        "Bříza"
        not in hass.states.get("sensor.pollen_birch").attributes["friendly_name"]
    )
