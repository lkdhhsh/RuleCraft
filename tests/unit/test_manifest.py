from __future__ import annotations

import json
from pathlib import Path

import pytest

from rulecraft.core.manifest import ManifestStore
from rulecraft.core.models import ManifestEntry
from rulecraft.exceptions import ManifestError


@pytest.mark.parametrize("destination", ["C:/outside.txt", "C:outside.txt"])
def test_manifest_rejects_windows_drive_destinations(tmp_path: Path, destination: str) -> None:
    manifest_path = tmp_path / ".rulecraft" / "manifest.json"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "entries": [
                    {
                        "dest_path": destination,
                        "owners": ["claude"],
                        "mode": "copy",
                        "source_hash": None,
                        "artifact_hash": "0" * 64,
                        "synced_at": "2026-01-01T00:00:00+00:00",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="project-relative"):
        ManifestStore(tmp_path).read()


def test_manifest_rejects_destination_that_escapes_through_symlink_parent(
    tmp_path: Path,
) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    linked_directory = tmp_path / "linked"
    try:
        linked_directory.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    manifest_path = tmp_path / ".rulecraft" / "manifest.json"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "entries": [
                    {
                        "dest_path": "linked/owned.md",
                        "owners": ["claude"],
                        "mode": "copy",
                        "source_hash": None,
                        "artifact_hash": "0" * 64,
                        "synced_at": "2026-01-01T00:00:00+00:00",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    store = ManifestStore(tmp_path)
    with pytest.raises(ManifestError, match="project root"):
        store.read()
    with pytest.raises(ManifestError, match="project root"):
        store.write(
            {
                Path("linked/owned.md"): ManifestEntry(
                    dest_path=Path("linked/owned.md"),
                    owners=("claude",),
                    mode="copy",
                    artifact_hash="0" * 64,
                    synced_at="2026-01-01T00:00:00+00:00",
                )
            }
        )


def test_manifest_write_rejects_symlinked_manifest_directory(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    try:
        (tmp_path / ".rulecraft").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    with pytest.raises(ManifestError, match="Manifest path escapes"):
        ManifestStore(tmp_path).write({})

    assert list(outside.iterdir()) == []


def test_manifest_write_cleans_temporary_file_when_fsync_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_fsync(file_descriptor: int) -> None:
        raise OSError("disk flush failed")

    monkeypatch.setattr("rulecraft.core.manifest.os.fsync", fail_fsync)

    with pytest.raises(ManifestError, match="Cannot write manifest"):
        ManifestStore(tmp_path).write({})

    assert not list((tmp_path / ".rulecraft").glob(".manifest-*.tmp"))
