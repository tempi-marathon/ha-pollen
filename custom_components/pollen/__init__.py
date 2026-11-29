"""The Pollen integration."""

from __future__ import annotations

import logging

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_LANGUAGE, CONFIG_VERSION, DOMAIN, OVERALL_SPECIES
from .coordinator import PollenConfigEntry, PollenCoordinator
from .localization import effective_language, merge_with_fallback, override_names

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BUTTON]


async def async_setup_entry(hass: HomeAssistant, entry: PollenConfigEntry) -> bool:
    """Set up Pollen from a config entry."""
    session = async_get_clientsession(hass)
    coordinator = PollenCoordinator(hass, entry, session)
    await coordinator.async_config_entry_first_refresh()

    option = entry.options.get(CONF_LANGUAGE)
    coordinator.language = effective_language(option, hass.config.language)
    coordinator.override_names = override_names(option)
    translations = await async_get_translations(
        hass, coordinator.language, "entity", [DOMAIN]
    )
    if coordinator.language != "en":
        # Explicit English fallback for any string missing in the chosen language.
        english = await async_get_translations(hass, "en", "entity", [DOMAIN])
        translations = merge_with_fallback(translations, english)
    coordinator.translations = translations

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: PollenConfigEntry) -> None:
    """Reload the entry so a changed language option takes effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: PollenConfigEntry) -> bool:
    """Migrate config entry to the latest version."""
    if entry.version > CONFIG_VERSION:
        # Entry written by a newer release (downgrade): do not guess.
        _LOGGER.error(
            "Config entry version %s is newer than supported version %s",
            entry.version,
            CONFIG_VERSION,
        )
        return False

    if entry.version < CONFIG_VERSION:
        registry = er.async_get(hass)
        unique_id = f"{entry.entry_id}_{OVERALL_SPECIES}"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        if entity_id is not None:
            entity = registry.async_get(entity_id)
            if entity is not None and entity.disabled_by is not None:
                registry.async_update_entity(entity_id, disabled_by=None)
                _LOGGER.info(
                    "Re-enabled Overall pollen sensor %s during v2 migration",
                    entity_id,
                )

        hass.config_entries.async_update_entry(entry, version=CONFIG_VERSION)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: PollenConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
