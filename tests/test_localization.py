"""Tests for the per-integration language helpers."""

from __future__ import annotations

import re

import pytest
from custom_components.pollen.const import (
    LANGUAGE_FOLLOW,
    LANGUAGE_NAMES,
    SPECIES_KEYS,
    SUPPORTED_LANGUAGES,
)
from custom_components.pollen.levels import LEVEL_LABELS
from custom_components.pollen.localization import (
    effective_language,
    entity_name,
    language_options,
    level_localized,
    merge_with_fallback,
    normalize_language,
    override_names,
    species_localized,
)

from .conftest import STRINGS_PATH, TRANSLATIONS_DIR, flatten_file, flatten_translations


def test_normalize_language() -> None:
    assert normalize_language("cs") == "cs"
    assert normalize_language("nl") == "nl"
    assert normalize_language("en") == "en"
    assert normalize_language(LANGUAGE_FOLLOW) == LANGUAGE_FOLLOW
    assert normalize_language(None) == LANGUAGE_FOLLOW
    assert normalize_language("de") == LANGUAGE_FOLLOW
    assert normalize_language(42) == LANGUAGE_FOLLOW


def test_effective_language() -> None:
    assert effective_language(None, "de") == "de"
    assert effective_language("follow", "en") == "en"
    assert effective_language("cs", "en") == "cs"
    assert effective_language("nl", "en") == "nl"
    assert effective_language("xx", "en") == "en"


def test_override_names_only_for_explicit_language() -> None:
    assert override_names("cs") is True
    assert override_names("nl") is True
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


def test_level_localized_dutch() -> None:
    assert level_localized(flatten_translations("nl"), "high") == "Hoog"
    assert species_localized(flatten_translations("nl"), "birch") == "Berk"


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
    assert strings == set(flatten_file(TRANSLATIONS_DIR / "nl.json"))


_PLACEHOLDER = re.compile(r"\{[^}]*\}")


@pytest.mark.parametrize("language", [c for c in SUPPORTED_LANGUAGES if c != "en"])
def test_translations_keep_english_placeholders(language: str) -> None:
    english = flatten_file(TRANSLATIONS_DIR / "en.json")
    chosen = flatten_file(TRANSLATIONS_DIR / f"{language}.json")
    for key, value in english.items():
        assert sorted(_PLACEHOLDER.findall(chosen[key])) == sorted(
            _PLACEHOLDER.findall(value)
        ), key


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


def test_missing_key_falls_back_to_english_for_dutch() -> None:
    chosen = {
        k: v
        for k, v in flatten_translations("nl").items()
        if not k.endswith(".birch.name")
    }
    merged = merge_with_fallback(chosen, flatten_translations("en"))
    assert entity_name(merged, "sensor", "birch") == "Birch"
    assert entity_name(merged, "sensor", "alder") == "Els"


def test_every_language_has_a_native_name() -> None:
    assert set(LANGUAGE_NAMES) == set(SUPPORTED_LANGUAGES)
    assert all(name.strip() for name in LANGUAGE_NAMES.values())


def test_follow_option_translated_in_every_file() -> None:
    key = "selector.language.options.follow"
    for path in (STRINGS_PATH, *TRANSLATIONS_DIR.glob("*.json")):
        assert flatten_file(path).get(key), path.name


def test_language_options_are_uniform_value_label_dicts() -> None:
    """Regression: a select with mixed str and dict options is rejected by HA."""
    options = language_options()
    assert all(isinstance(o, dict) for o in options)
    assert all(set(o) == {"value", "label"} for o in options)
    assert [o["value"] for o in options] == [LANGUAGE_FOLLOW, *SUPPORTED_LANGUAGES]
    assert all(o["label"] for o in options)
