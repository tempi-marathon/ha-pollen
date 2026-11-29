"""Release-pipeline safety checks (no network, no GitHub).

Covers the tag validation script and static properties of the workflows:
untrusted text never reaches a shell, actions are pinned to commit SHAs,
release assets are never clobbered and are attested.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / ".github" / "scripts" / "validate_tag.py"
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
SHA_RE = re.compile(r"[0-9a-f]{40}")


def _run_validator(tag: str | None, tmp_path: Path) -> tuple[int, str]:
    output = tmp_path / "github_output"
    output.write_text("")
    env = {k: v for k, v in os.environ.items() if k != "TAG"}
    env["GITHUB_OUTPUT"] = str(output)
    if tag is not None:
        env["TAG"] = tag
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, output.read_text()


@pytest.mark.parametrize(
    ("tag", "version"),
    [
        ("v1.2.3", "1.2.3"),
        ("1.2.3", "1.2.3"),
        ("v0.1.15", "0.1.15"),
        ("v1.2.3-rc.1", "1.2.3-rc.1"),
    ],
)
def test_validate_tag_accepts_version_tags(
    tag: str, version: str, tmp_path: Path
) -> None:
    code, output = _run_validator(tag, tmp_path)
    assert code == 0
    assert f"tag={tag}\n" in output
    assert f"version={version}\n" in output


@pytest.mark.parametrize(
    "tag",
    [
        'v1"; echo pwn #',
        "$(id)",
        "`id`",
        "v1.2.3; rm -rf /",
        "",
        "v1.2",
        "latest",
        "v1.2.3\n",
        "v1.2.3\nversion=9.9.9",
        "../v1.2.3",
        "v1.2.3 ",
    ],
)
def test_validate_tag_rejects_hostile_or_malformed_tags(
    tag: str, tmp_path: Path
) -> None:
    code, output = _run_validator(tag, tmp_path)
    assert code != 0
    assert output == ""


def test_validate_tag_rejects_missing_tag(tmp_path: Path) -> None:
    code, output = _run_validator(None, tmp_path)
    assert code != 0
    assert output == ""


def _load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _steps(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_no_expression_interpolation_inside_run_blocks(path: Path) -> None:
    for step in _steps(_load(path)):
        assert "${{" not in step.get("run", ""), step


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_commit_sha(path: Path) -> None:
    for step in _steps(_load(path)):
        uses = step.get("uses")
        if uses is None or uses.startswith("./"):
            continue
        _, _, ref = uses.partition("@")
        assert SHA_RE.fullmatch(ref), uses


def test_release_workflow_never_clobbers_assets() -> None:
    text = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
    assert "--clobber" not in text


def test_release_job_is_attested_and_least_privilege() -> None:
    workflow = _load(ROOT / ".github" / "workflows" / "release.yaml")
    assert workflow["permissions"] == {"contents": "read"}
    job_permissions = workflow["jobs"]["release"]["permissions"]
    assert job_permissions["id-token"] == "write"
    assert job_permissions["attestations"] == "write"
    uses = [step.get("uses", "") for step in _steps(workflow)]
    assert any(u.startswith("actions/attest-build-provenance@") for u in uses)
