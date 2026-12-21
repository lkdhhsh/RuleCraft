from __future__ import annotations

from pathlib import Path

import pytest

from rulecraft.adapters.base import mirror_artifact, rendered_artifact
from rulecraft.exceptions import SyncError
from rulecraft.fs.hashing import hash_path
from rulecraft.fs.strategy import SyncStrategy


def test_copy_strategy_replaces_existing_file_atomically(tmp_path: Path) -> None:
    destination = tmp_path / "generated.md"
    destination.write_text("old", encoding="utf-8")
    artifact = rendered_artifact("generated.md", "test", "new")

    mode = SyncStrategy().materialize(artifact, destination, "copy")

    assert mode == "copy"
    assert destination.read_text(encoding="utf-8") == "new"
    assert list(tmp_path.glob("*.bak")) == []


def test_auto_strategy_falls_back_to_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "SKILL.md").write_text("skill", encoding="utf-8")
    destination = tmp_path / "target"
    artifact = mirror_artifact("target", "test", source)
    monkeypatch.setattr(
        "rulecraft.fs.strategy.os.symlink",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("no links")),
    )

    mode = SyncStrategy().materialize(artifact, destination, "auto")

    assert mode == "copy"
    assert destination.is_dir()
    assert not destination.is_symlink()
    assert hash_path(destination) == hash_path(source)


def test_symlink_strategy_materializes_directory_when_supported(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "SKILL.md").write_text("skill", encoding="utf-8")
    destination = tmp_path / "target"
    artifact = mirror_artifact("target", "test", source)

    try:
        mode = SyncStrategy().materialize(artifact, destination, "symlink")
    except SyncError as exc:
        pytest.skip(f"symlink unavailable in this environment: {exc}")

    assert mode == "symlink"
    assert destination.is_symlink()
    assert hash_path(destination) == hash_path(source)
