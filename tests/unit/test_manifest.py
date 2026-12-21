from __future__ import annotations

import json
from pathlib import Path

import pytest

from rulecraft.core.manifest import ManifestStore
from rulecraft.exceptions import ManifestError


@pytest.mark.parametrize("destination", ["C:/outside.txt", "C:outside.txt"])
def test_manifest_rejects_windows_drive_destinations(
    tmp_path: Path, destination: str
) -> None:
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
