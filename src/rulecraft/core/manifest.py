"""Persistent state for generated artifacts."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Mapping
from pathlib import Path, PurePosixPath, PureWindowsPath

from pydantic import ValidationError

from rulecraft.core.models import ManifestEntry, ManifestFile
from rulecraft.exceptions import ManifestError


class ManifestStore:
    """Read and atomically replace the project-local sync manifest."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.path = self.root / ".rulecraft" / "manifest.json"

    def read(self) -> dict[Path, ManifestEntry]:
        """Return manifest entries keyed by project-relative destination path."""
        self._ensure_manifest_path_is_within_root()
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            manifest = ManifestFile.model_validate(raw)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
            raise ManifestError(f"Cannot read manifest at {self.path}: {exc}") from exc

        entries: dict[Path, ManifestEntry] = {}
        seen_keys: set[str] = set()
        for entry in manifest.entries:
            destination = _normalize_destination(entry.dest_path)
            if not destination_is_within_root(self.root, destination):
                raise ManifestError(
                    f"Manifest destination escapes the project root through a symlink: "
                    f"{entry.dest_path}"
                )
            key = destination.as_posix().casefold()
            if key in seen_keys:
                raise ManifestError(f"Duplicate manifest destination {destination}")
            seen_keys.add(key)
            entries[destination] = entry
        return entries

    def write(self, entries: Mapping[Path, ManifestEntry]) -> None:
        """Write entries to disk using a temporary file and atomic replace."""
        self._ensure_manifest_path_is_within_root()
        for entry in entries.values():
            destination = _normalize_destination(entry.dest_path)
            if not destination_is_within_root(self.root, destination):
                raise ManifestError(
                    f"Manifest destination escapes the project root through a symlink: "
                    f"{entry.dest_path}"
                )
        manifest = ManifestFile(
            entries=tuple(
                entries[key] for key in sorted(entries, key=lambda path: path.as_posix().casefold())
            )
        )
        payload = manifest.model_dump(mode="json")
        payload["entries"] = [
            {**entry, "dest_path": Path(entry["dest_path"]).as_posix()}
            for entry in payload["entries"]
        ]
        serialized = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=self.path.parent,
                prefix=".manifest-",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_file.write(serialized)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
                temporary_path = Path(temporary_file.name)
            os.replace(temporary_path, self.path)
        except OSError as exc:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise ManifestError(f"Cannot write manifest at {self.path}: {exc}") from exc

    def _ensure_manifest_path_is_within_root(self) -> None:
        if not destination_is_within_root(self.root, Path(".rulecraft") / "manifest.json"):
            raise ManifestError("Manifest path escapes the project root through a symlink")


def _normalize_destination(path: Path) -> Path:
    raw_path = path.as_posix().replace("\\", "/")
    pure = PurePosixPath(raw_path)
    windows_path = PureWindowsPath(raw_path)
    if pure.is_absolute() or windows_path.drive or ".." in pure.parts:
        raise ManifestError(f"Manifest destination must be project-relative: {path}")
    normalized = Path(*[part for part in pure.parts if part not in ("", ".")])
    if not normalized.parts:
        raise ManifestError("Manifest destination cannot be empty")
    return normalized


def destination_is_within_root(root: Path, destination: Path) -> bool:
    """Return whether resolving a destination keeps it inside the project root."""
    resolved_root = root.resolve()
    try:
        resolved_destination = (resolved_root / destination).resolve(strict=False)
    except (OSError, RuntimeError):
        return False
    return resolved_destination != resolved_root and resolved_destination.is_relative_to(
        resolved_root
    )
