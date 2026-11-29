"""Shared entity helpers for Pollen."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN
from .coordinator import PollenCoordinator
from .localization import entity_name


def pollen_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Device info for the Pollen service device."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.data.get(CONF_NAME) or entry.title or "Pollen",
        manufacturer="Open-Meteo",
        model="Pollen",
        entry_type=DeviceEntryType.SERVICE,
        configuration_url="https://open-meteo.com/en/docs/air-quality-api",
    )


class PollenEntity(CoordinatorEntity[PollenCoordinator]):
    """Base entity tied to a Pollen config entry."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: PollenCoordinator,
        entry: ConfigEntry,
        platform: str,
        translation_key: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._platform = platform
        self._translation_key = translation_key
        self._attr_translation_key = translation_key
        self._attr_device_info = pollen_device_info(entry)

    async def async_added_to_hass(self) -> None:
        """Apply the chosen display language once the entity ID exists.

        The name is set after registration on purpose: entity IDs are derived
        from the Home Assistant language, only the displayed name follows the
        integration language option. A name customised in the entity registry
        still takes precedence.
        """
        await super().async_added_to_hass()
        if not self.coordinator.override_names:
            return
        name = entity_name(
            self.coordinator.translations, self._platform, self._translation_key
        )
        if name is not None:
            self._attr_name = name
