"""Pure language helpers (no Home Assistant imports) for the language option."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TypedDict

from .const import DOMAIN, LANGUAGE_FOLLOW, LANGUAGE_NAMES, SUPPORTED_LANGUAGES

_PREFIX = f"component.{DOMAIN}.entity"


class LanguageOption(TypedDict):
    """Shape of a select-selector option (value/label)."""

    value: str
    label: str


def normalize_language(value: object) -> str:
    """Return a supported language code, or ``follow`` for anything else."""
    if isinstance(value, str) and value in SUPPORTED_LANGUAGES:
        return value
    return LANGUAGE_FOLLOW


def language_options() -> list[LanguageOption]:
    """Options for the language dropdown.

    Every entry must be a value/label dict: Home Assistant's select selector
    rejects a list that mixes plain strings and dicts. The label of ``follow``
    is replaced by its translation in the frontend.
    """
    options: list[LanguageOption] = [
        {"value": LANGUAGE_FOLLOW, "label": "Follow Home Assistant system language"}
    ]
    options.extend(
        {"value": code, "label": name} for code, name in LANGUAGE_NAMES.items()
    )
    return options


def effective_language(option: object, ha_language: str) -> str:
    """The language whose translations are used for display strings."""
    normalized = normalize_language(option)
    return ha_language if normalized == LANGUAGE_FOLLOW else normalized


def override_names(option: object) -> bool:
    """True only when an explicit supported language is chosen."""
    return normalize_language(option) != LANGUAGE_FOLLOW


def merge_with_fallback(
    chosen: Mapping[str, str], fallback: Mapping[str, str]
) -> dict[str, str]:
    """Chosen-language strings, with English filling any missing keys."""
    return {**fallback, **chosen}


def entity_name(translations: Mapping[str, str], platform: str, key: str) -> str | None:
    """Translated entity name, or None when missing."""
    return translations.get(f"{_PREFIX}.{platform}.{key}.name")


def level_localized(
    translations: Mapping[str, str], level_label: str | None
) -> str | None:
    """Translated overall level name, or None when no level or no translation."""
    if level_label is None:
        return None
    return translations.get(f"{_PREFIX}.sensor.overall.state.{level_label}")


def species_localized(
    translations: Mapping[str, str], species: str | None
) -> str | None:
    """Translated species name, or None when no species or no translation."""
    if species is None:
        return None
    return entity_name(translations, "sensor", species)
