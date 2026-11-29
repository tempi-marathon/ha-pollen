"""Entity / attribute contract regression test (constitution principle I).

``fixtures/contract_main.json`` is generated from the pre-hardening ``main``
(commit 04d69ec) by ``fixtures/generate_contract.py``. This test fails if
entity IDs, unique IDs, units, states or attribute keys drift from it.
Volatile or intentionally relocated data is excluded: the ``icon`` attribute
(moved to ``icons.json``) and the long forecast lists (summarised).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

FIXTURE = Path(__file__).parent / "fixtures" / "contract_main.json"
EXCLUDED_ATTRIBUTES = {"icon"}
LIST_ATTRIBUTES = {"forecast_hourly", "forecast_daily"}


def _summarise(value: Any) -> Any:
    if isinstance(value, list):
        return {"len": len(value), "first": value[0] if value else None}
    return value


async def snapshot(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    registry = er.async_get(hass)
    entities: dict[str, Any] = {}
    for reg in er.async_entries_for_config_entry(registry, entry.entry_id):
        record: dict[str, Any] = {
            "entity_id": reg.entity_id,
            "domain": reg.domain,
            "disabled_by": str(reg.disabled_by) if reg.disabled_by else None,
            "entity_category": str(reg.entity_category)
            if reg.entity_category
            else None,
            "device_class": reg.original_device_class,
            "unit": reg.unit_of_measurement,
            "translation_key": reg.translation_key,
        }
        state = hass.states.get(reg.entity_id)
        if state is not None:
            record["state"] = state.state
            record["attributes"] = {
                key: _summarise(value) if key in LIST_ATTRIBUTES else value
                for key, value in sorted(state.attributes.items())
                if key not in EXCLUDED_ATTRIBUTES
            }
        entities[reg.unique_id] = record
    return dict(sorted(entities.items()))


async def test_contract_matches_baseline(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_provider: AiohttpClientMocker,
) -> None:
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    current = await snapshot(hass, mock_config_entry)
    if os.environ.get("UPDATE_CONTRACT"):
        FIXTURE.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
        return
    assert current == json.loads(FIXTURE.read_text(encoding="utf-8"))
