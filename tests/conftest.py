"""Shared test helpers and Home Assistant harness fixtures."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from custom_components.pollen.const import (
    API_KEYS,
    DOMAIN,
    OPEN_METEO_URL,
)
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

TEST_LATITUDE = 52.520008
TEST_LONGITUDE = 13.404954
CURRENT_TIME = "2026-11-29T10:00"
UTC_OFFSET_SECONDS = 3600
HOURS = 96  # 4 forecast days

TRANSLATIONS_DIR = (
    Path(__file__).parent.parent / "custom_components" / "pollen" / "translations"
)
STRINGS_PATH = TRANSLATIONS_DIR.parent / "strings.json"


def _flatten(prefix: str, node: Any, out: dict[str, str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _flatten(f"{prefix}.{key}" if prefix else key, value, out)
    else:
        out[prefix] = str(node)


def flatten_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    _flatten("", json.loads(path.read_text(encoding="utf-8")), out)
    return out


def flatten_translations(language: str) -> dict[str, str]:
    """Flat ``component.pollen.<path>`` keys, as async_get_translations returns."""
    flat = flatten_file(TRANSLATIONS_DIR / f"{language}.json")
    return {f"component.pollen.{key}": value for key, value in flat.items()}


@pytest.fixture(autouse=True)
def _auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let the harness load ``custom_components.pollen``."""


def build_payload(
    *,
    current: dict[str, float | None] | None = None,
    hourly: dict[str, list[float | None]] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """A valid Open-Meteo air-quality payload with deterministic values."""
    start = datetime(2026, 11, 29)
    times = [
        (start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(HOURS)
    ]
    default_current = {
        "alder_pollen": 0.0,
        "birch_pollen": 25.0,
        "grass_pollen": 4.0,
        "mugwort_pollen": 0.0,
        "olive_pollen": 0.0,
        "ragweed_pollen": 0.0,
    }
    default_hourly = {
        key: [float((i + n) % 7) for i in range(HOURS)]
        for n, key in enumerate(API_KEYS)
    }
    payload: dict[str, Any] = {
        "latitude": 52.52,
        "longitude": 13.4,
        "utc_offset_seconds": UTC_OFFSET_SECONDS,
        "current": {
            "time": CURRENT_TIME,
            **(default_current if current is None else current),
        },
        "hourly": {"time": times, **(default_hourly if hourly is None else hourly)},
    }
    payload.update(extra)
    return payload


@pytest.fixture
def provider_payload() -> Callable[..., dict[str, Any]]:
    """Factory for valid provider payloads."""
    return build_payload


@pytest.fixture
def mock_provider(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Serve a valid payload from the Open-Meteo URL (no live network)."""
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    return aioclient_mock


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A version-2 config entry at the Berlin test location."""
    return MockConfigEntry(
        domain=DOMAIN,
        version=2,
        entry_id="01JTESTPOLLENENTRY0000000",
        title="Pollen",
        unique_id=f"{TEST_LATITUDE:.4f}_{TEST_LONGITUDE:.4f}",
        data={
            CONF_NAME: "Pollen",
            CONF_LATITUDE: TEST_LATITUDE,
            CONF_LONGITUDE: TEST_LONGITUDE,
        },
    )


def enable_entity(
    hass: HomeAssistant, entry: MockConfigEntry, domain: str, key: str
) -> str:
    """Pre-register an entity that is disabled by default as enabled.

    Must be called after ``entry.add_to_hass`` and before setup. Returns the
    entity ID.
    """
    registry = er.async_get(hass)
    reg = registry.async_get_or_create(
        domain,
        DOMAIN,
        f"{entry.entry_id}_{key}",
        config_entry=entry,
        suggested_object_id=f"pollen_{key}",
        translation_key=key,
    )
    return reg.entity_id
