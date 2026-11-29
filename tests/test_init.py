"""Setup, unload, options reload and migration tests."""

from __future__ import annotations

from custom_components.pollen import async_migrate_entry
from custom_components.pollen.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

SPECIES = ("alder", "birch", "grass", "mugwort", "olive", "ragweed")
DISABLED_BY_DEFAULT = {"last_fetch", "data_time", "last_error", "refresh"}


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_creates_expected_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, mock_config_entry.entry_id)
    keys = {e.unique_id.removeprefix(f"{mock_config_entry.entry_id}_") for e in entries}
    assert keys == {"overall", *SPECIES, *DISABLED_BY_DEFAULT}
    assert len(entries) == 11  # 4 diagnostic/overall sensors + 6 species + button

    for reg in entries:
        key = reg.unique_id.removeprefix(f"{mock_config_entry.entry_id}_")
        if key in DISABLED_BY_DEFAULT:
            assert reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION
            assert hass.states.get(reg.entity_id) is None
        else:
            assert reg.disabled_by is None
            assert hass.states.get(reg.entity_id) is not None


async def test_unload_removes_entities_and_runtime_data_is_reusable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED

    state = hass.states.get("sensor.pollen_birch")
    assert state is not None
    assert state.state == "unavailable"
    assert state.attributes.get("restored") is True

    # A second setup works from a clean slate.
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.pollen_birch").state == "25.0"


async def test_options_update_reloads_entry_with_new_language(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    first = mock_config_entry.runtime_data
    assert first.language == "en"

    hass.config_entries.async_update_entry(
        mock_config_entry, options={"language": "cs"}
    )
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    second = mock_config_entry.runtime_data
    assert second is not first
    assert second.language == "cs"
    assert second.override_names is True


async def test_migration_v1_reenables_disabled_overall_sensor(
    hass: HomeAssistant,
    mock_provider: AiohttpClientMocker,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        entry_id="01JMIGRATIONENTRY0000000",
        unique_id="52.5200_13.4050",
        data={"name": "Pollen", "latitude": 52.520008, "longitude": 13.404954},
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    reg = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_overall",
        config_entry=entry,
        suggested_object_id="pollen_overall",
        disabled_by=er.RegistryEntryDisabler.USER,
    )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.version == 2
    assert registry.async_get(reg.entity_id).disabled_by is None
    assert hass.states.get(reg.entity_id) is not None


async def test_migration_v2_is_left_untouched(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.version == 2


async def test_entry_from_a_newer_version_is_refused(
    hass: HomeAssistant,
    mock_provider: AiohttpClientMocker,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=3,
        data={"name": "Pollen", "latitude": 52.52, "longitude": 13.4},
    )
    entry.add_to_hass(hass)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert entry.version == 3
    assert not hass.states.async_entity_ids("sensor")


async def test_migrate_hook_itself_refuses_newer_versions(
    hass: HomeAssistant,
) -> None:
    """Direct call: do not rely on Home Assistant core to catch downgrades."""
    entry = MockConfigEntry(domain=DOMAIN, version=3, data={})
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry) is False
    assert entry.version == 3
    entry_v2 = MockConfigEntry(domain=DOMAIN, version=2, data={})
    entry_v2.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry_v2) is True
