"""Regenerate ``contract_main.json`` from the pre-hardening ``main`` commit.

Usage (from the repository root, inside the test virtualenv)::

    python tests/fixtures/generate_contract.py

It exports the integration at ``BASELINE_COMMIT`` into a temporary directory,
copies the current tests next to it and runs ``test_contract.py`` there in
update mode, so the fixture describes the *old* behaviour rather than whatever
the working tree currently does.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASELINE_COMMIT = "04d69ec"
ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        archive = subprocess.run(  # noqa: S603
            ["git", "archive", BASELINE_COMMIT, "custom_components"],  # noqa: S607
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        subprocess.run(  # noqa: S603
            ["tar", "-x", "-C", str(tmp)],  # noqa: S607
            input=archive.stdout,
            check=True,
        )
        shutil.copytree(ROOT / "tests", tmp / "tests")
        for name in ("pytest.ini", "pyproject.toml"):
            shutil.copy(ROOT / name, tmp / name)
        env = {**os.environ, "UPDATE_CONTRACT": "1"}
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/test_contract.py",
                "--no-cov",
                "-p",
                "no:cacheprovider",
                "-q",
            ],
            cwd=tmp,
            env=env,
            check=True,
        )
        shutil.copy(
            tmp / "tests" / "fixtures" / "contract_main.json",
            ROOT / "tests" / "fixtures" / "contract_main.json",
        )
    print(f"Wrote tests/fixtures/contract_main.json from {BASELINE_COMMIT}")


if __name__ == "__main__":
    main()
