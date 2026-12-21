"""Stable hashes for files and directory trees."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path


def hash_path(path: Path) -> str | None:
    """Hash a file or directory tree, returning ``None`` when absent."""
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() and not path.exists():
        return hashlib.sha256(os.readlink(path).encode("utf-8")).hexdigest()
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    if not path.is_dir():
        return hashlib.sha256(str(path.stat().st_mode).encode("ascii")).hexdigest()

    digest = hashlib.sha256()
    files = sorted(item for item in path.rglob("*") if item.is_file())
    for item in files:
        relative = item.relative_to(path).as_posix().encode("utf-8")
        content = item.read_bytes()
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()
