#!/usr/bin/env python3
"""Fail when a version override in requirements_test.overrides is no longer needed.

Each override (``name==version``) exists because the Home Assistant version used by
the pytest harness pins ``name`` to something older/vulnerable. This asks PyPI whether
the *latest* harness release now depends on a Home Assistant release whose pin for that
package is already at or above the override. If so the override can be removed.

Exit codes: 0 = overrides still needed, 1 = at least one can be removed,
2 = could not determine (network/metadata problem).
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

HARNESS = "pytest-homeassistant-custom-component"
PYPI = "https://pypi.org/pypi/{name}/json"
PYPI_VERSION = "https://pypi.org/pypi/{name}/{version}/json"
OVERRIDES_FILE = Path(__file__).resolve().parents[2] / "requirements_test.overrides"


def parse_overrides(text: str) -> dict[str, str]:
    """``name==version`` lines (comments and blanks ignored), names lower-cased."""
    pins: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)", line)
        if match is None:
            raise ValueError(f"Unsupported override line: {raw!r}")
        pins[match.group(1).lower()] = match.group(2)
    return pins


def version_key(version: str) -> tuple[int, ...]:
    """Numeric release tuple, enough for ordinary x.y.z comparisons."""
    return tuple(int(part) for part in re.findall(r"\d+", version.split("+", 1)[0]))


def pinned_version(requires_dist: list[str], package: str) -> str | None:
    """The ``==`` pin of ``package`` in a requires_dist list, if there is one."""
    for requirement in requires_dist:
        match = re.match(
            rf"{re.escape(package)}\s*==\s*([0-9][0-9A-Za-z.]*)",
            requirement,
            flags=re.IGNORECASE,
        )
        if match:
            return match.group(1)
    return None


def removable(
    overrides: dict[str, str], ha_requires: list[str]
) -> dict[str, str | None]:
    """Overrides whose upstream pin is now >= the override (or gone) -> upstream pin."""
    result: dict[str, str | None] = {}
    for package, wanted in overrides.items():
        upstream = pinned_version(ha_requires, package)
        if upstream is None or version_key(upstream) >= version_key(wanted):
            result[package] = upstream
    return result


def _fetch(url: str) -> dict[str, Any]:
    if not url.startswith("https://pypi.org/"):
        raise ValueError("refusing to fetch a non-PyPI URL")
    with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310
        return json.load(response)


def main() -> int:
    overrides = parse_overrides(OVERRIDES_FILE.read_text(encoding="utf-8"))
    if not overrides:
        print("No overrides present; nothing to check.")
        return 0
    try:
        harness = _fetch(PYPI.format(name=HARNESS))["info"]
        harness_requires: list[str] = harness.get("requires_dist") or []
        ha_version = pinned_version(harness_requires, "homeassistant")
        if ha_version is None:
            raise ValueError("latest harness has no exact homeassistant pin")
        ha = _fetch(PYPI_VERSION.format(name="homeassistant", version=ha_version))
        ha_requires: list[str] = ha["info"].get("requires_dist") or []
    except (OSError, ValueError, KeyError) as err:
        print(f"::warning::Could not check overrides: {type(err).__name__}")
        return 2

    print(
        f"Latest harness {harness['version']} -> homeassistant=={ha_version}; "
        f"overrides: {overrides}"
    )
    done = removable(overrides, ha_requires)
    if not done:
        print("Overrides are still needed.")
        return 0
    for package, upstream in done.items():
        print(
            f"::error::Override {package}=={overrides[package]} can be removed: "
            f"homeassistant {ha_version} (latest harness) pins {package} "
            f"{upstream or 'no longer'}."
        )
    print(
        "To remove: bump pytest-homeassistant-custom-component in "
        "requirements_test.in, delete the entry from requirements_test.overrides, "
        "recompile the lock (see requirements_test.in) and drop --no-deps if no "
        "overrides remain."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
