"""Validate that a pushed release tag matches the package version."""

from __future__ import annotations

import os
import re
import sys
import tomllib
from pathlib import Path

TAG_PATTERN = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+(?:a[0-9]+|b[0-9]+|rc[0-9]+)?")
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    tag = os.environ.get("RELEASE_TAG", "")
    if not TAG_PATTERN.fullmatch(tag):
        print(f"Invalid release tag: {tag}", file=sys.stderr)
        return 1

    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    if tag[1:] != version:
        print(f"Tag {tag} does not match project version {version}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
