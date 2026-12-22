"""Pure-logic tests for the lock-override expiry check (no network)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / ".github" / "scripts" / "check_overrides.py"
spec = importlib.util.spec_from_file_location("check_overrides", SCRIPT)
assert spec is not None
assert spec.loader is not None
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

OVERRIDES_FILE = Path(__file__).parent.parent / "requirements_test.overrides"


def test_parse_overrides_ignores_comments_and_blanks() -> None:
    text = "# why\n\nPillow==13.0.0  # inline\n"
    assert check.parse_overrides(text) == {"pillow": "13.0.0"}


@pytest.mark.parametrize("line", ["pillow>=13", "pillow", "pillow==", "== 1.0"])
def test_parse_overrides_rejects_other_specifiers(line: str) -> None:
    with pytest.raises(ValueError):
        check.parse_overrides(line)


def test_repository_overrides_file_parses_and_names_pillow() -> None:
    parsed = check.parse_overrides(OVERRIDES_FILE.read_text(encoding="utf-8"))
    assert parsed["pillow"] == "13.0.0"


def test_version_key_compares_numerically() -> None:
    assert check.version_key("13.0.0") > check.version_key("12.3.0")
    assert check.version_key("12.10.0") > check.version_key("12.9.9")
    assert check.version_key("13.0.0") == check.version_key("13.0.0")


def test_pinned_version_finds_exact_pin_case_insensitively() -> None:
    requires = ["aiohttp==3.14.5", "Pillow==12.3.0", "pytest>=9"]
    assert check.pinned_version(requires, "pillow") == "12.3.0"
    assert check.pinned_version(requires, "missing") is None


def test_override_still_needed_while_upstream_pins_older_version() -> None:
    assert check.removable({"pillow": "13.0.0"}, ["Pillow==12.3.0"]) == {}


@pytest.mark.parametrize(
    ("requires", "upstream"),
    [(["Pillow==13.0.0"], "13.0.0"), (["Pillow==13.1.0"], "13.1.0"), ([], None)],
)
def test_override_removable_when_upstream_caught_up_or_pin_dropped(
    requires: list[str], upstream: str | None
) -> None:
    assert check.removable({"pillow": "13.0.0"}, requires) == {"pillow": upstream}


def test_lock_applies_every_override() -> None:
    """Dependabot recompiles the lock without --override; catch that drift."""
    lock = (OVERRIDES_FILE.parent / "requirements_test.txt").read_text(encoding="utf-8")
    overrides = check.parse_overrides(OVERRIDES_FILE.read_text(encoding="utf-8"))
    for name, version in overrides.items():
        assert f"\n{name}=={version} " in lock, (
            f"requirements_test.txt does not pin {name}=={version}; recompile with "
            "--override requirements_test.overrides (see header of the lock)"
        )
