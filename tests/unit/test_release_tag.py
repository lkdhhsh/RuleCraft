from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "check_release_tag.py"
PROJECT_ROOT = SCRIPT.parent.parent
PROJECT_VERSION = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
    "project"
]["version"]


def _check_tag(tag: str, *, cwd: Path = PROJECT_ROOT) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["RELEASE_TAG"] = tag
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=cwd,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )


def test_release_tag_matches_project_version() -> None:
    result = _check_tag(f"v{PROJECT_VERSION}")

    assert result.returncode == 0
    assert not result.stderr


def test_release_tag_must_match_project_version() -> None:
    major, minor, patch = (int(part) for part in PROJECT_VERSION.split("."))
    mismatched_version = f"{major}.{minor}.{patch + 1}"
    result = _check_tag(f"v{mismatched_version}")

    assert result.returncode == 1
    assert f"does not match project version {PROJECT_VERSION}" in result.stderr


def test_release_tag_must_have_supported_version_format() -> None:
    result = _check_tag("vlatest")

    assert result.returncode == 1
    assert "Invalid release tag" in result.stderr


def test_release_tag_checker_does_not_depend_on_current_directory(tmp_path: Path) -> None:
    result = _check_tag(f"v{PROJECT_VERSION}", cwd=tmp_path)

    assert result.returncode == 0
