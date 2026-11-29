"""Shared test helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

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
