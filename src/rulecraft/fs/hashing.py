"""Stable hashes for files and directory trees."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path


def hash_path(path: Path, *, allowed_root: Path | None = None) -> str | None:
    """Hash a file or directory tree, returning ``None`` when absent."""
    resolved_root = allowed_root.resolve() if allowed_root is not None else None
    if not path.exists() and not path.is_symlink():
        return None
    if (
        path.is_symlink()
        and resolved_root is not None
        and not _resolves_within(path, resolved_root)
    ):
        return hashlib.sha256(os.readlink(path).encode("utf-8")).hexdigest()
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
        if (
            item.is_symlink()
            and resolved_root is not None
            and not _resolves_within(item, resolved_root)
        ):
            content = os.readlink(item).encode("utf-8")
        else:
            content = item.read_bytes()
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def _resolves_within(path: Path, root: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root)
    except (OSError, RuntimeError):
        return False
