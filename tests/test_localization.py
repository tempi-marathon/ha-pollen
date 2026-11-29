"""Tests for the per-integration language helpers."""

from __future__ import annotations

import pytest
from custom_components.pollen.const import (
    LANGUAGE_FOLLOW,
    SPECIES_KEYS,
    SUPPORTED_LANGUAGES,
)
from custom_components.pollen.levels import LEVEL_LABELS
from custom_components.pollen.localization import (
    effective_language,
    entity_name,
    level_localized,
    merge_with_fallback,
    normalize_language,
    override_names,
    species_localized,
)

from .conftest import STRINGS_PATH, TRANSLATIONS_DIR, flatten_file, flatten_translations


def test_normalize_language() -> None:
    assert normalize_language("cs") == "cs"
    assert normalize_language("en") == "en"
    assert normalize_language(LANGUAGE_FOLLOW) == LANGUAGE_FOLLOW
    assert normalize_language(None) == LANGUAGE_FOLLOW
    assert normalize_language("de") == LANGUAGE_FOLLOW
    assert normalize_language(42) == LANGUAGE_FOLLOW


def test_effective_language() -> None:
    assert effective_language(None, "de") == "de"
    assert effective_language("follow", "en") == "en"
    assert effective_language("cs", "en") == "cs"
    assert effective_language("xx", "en") == "en"


def test_override_names_only_for_explicit_language() -> None:
    assert override_names("cs") is True
    assert override_names("follow") is False
    assert override_names(None) is False
    assert override_names("xx") is False


def test_entity_name_lookup() -> None:
    tr = flatten_translations("cs")
    assert entity_name(tr, "sensor", "birch") == "Bříza"
    assert entity_name(tr, "button", "refresh") == "Aktualizovat"
    assert entity_name(tr, "sensor", "nope") is None


def test_none_inputs_give_none() -> None:
    tr = flatten_translations("cs")
    assert level_localized(tr, None) is None
    assert species_localized(tr, None) is None


def test_missing_key_gives_none_not_raw_key() -> None:
    assert level_localized({}, "high") is None
    assert species_localized({}, "birch") is None


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
@pytest.mark.parametrize("label", list(LEVEL_LABELS.values()))
def test_level_localized_for_every_level(language: str, label: str) -> None:
    value = level_localized(flatten_translations(language), label)
    assert value


def test_level_localized_czech_differs_from_raw() -> None:
    assert level_localized(flatten_translations("cs"), "high") == "Vysoké"
    assert level_localized(flatten_translations("en"), "high") == "High"


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
@pytest.mark.parametrize("species", SPECIES_KEYS)
def test_species_localized_for_every_species(language: str, species: str) -> None:
    assert species_localized(flatten_translations(language), species)


def test_supported_languages_match_shipped_translations() -> None:
    shipped = {p.stem for p in TRANSLATIONS_DIR.glob("*.json")}
    assert shipped == set(SUPPORTED_LANGUAGES)


def test_translation_files_have_same_keys() -> None:
    strings = set(flatten_file(STRINGS_PATH))
    assert strings == set(flatten_file(TRANSLATIONS_DIR / "en.json"))
    assert strings == set(flatten_file(TRANSLATIONS_DIR / "cs.json"))


def test_missing_key_falls_back_to_english() -> None:
    english = flatten_translations("en")
    chosen = {
        k: v
        for k, v in flatten_translations("cs").items()
        if not k.endswith((".birch.name", ".overall.state.high"))
    }
    merged = merge_with_fallback(chosen, english)
    assert entity_name(merged, "sensor", "birch") == "Birch"
    assert species_localized(merged, "birch") == "Birch"
    assert level_localized(merged, "high") == "High"
    # Strings present in the chosen language still win.
    assert entity_name(merged, "sensor", "alder") == "Olše"
