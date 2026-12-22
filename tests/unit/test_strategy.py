from __future__ import annotations

import os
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


def test_replace_path_cleans_staged_file_when_backup_move_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "generated.md"
    destination.write_text("old", encoding="utf-8")
    staged = tmp_path / ".generated-staged.tmp"
    staged.write_text("new", encoding="utf-8")

    def fail_replace(source: Path, target: Path) -> None:
        raise OSError("destination is locked")

    monkeypatch.setattr("rulecraft.fs.strategy.os.replace", fail_replace)

    with pytest.raises(OSError, match="destination is locked"):
        SyncStrategy()._replace_path(destination, staged)

    assert destination.read_text(encoding="utf-8") == "old"
    assert not staged.exists()
    assert not list(tmp_path.glob("*.bak"))


def test_replace_path_restores_backup_when_staged_move_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "generated.md"
    destination.write_text("old", encoding="utf-8")
    staged = tmp_path / ".generated-staged.tmp"
    staged.write_text("new", encoding="utf-8")
    original_replace = os.replace
    calls = 0

    def fail_staged_move(source: Path, target: Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("staged move failed")
        original_replace(source, target)

    monkeypatch.setattr("rulecraft.fs.strategy.os.replace", fail_staged_move)

    with pytest.raises(OSError, match="staged move failed"):
        SyncStrategy()._replace_path(destination, staged)

    assert calls == 3
    assert destination.read_text(encoding="utf-8") == "old"
    assert not staged.exists()
    assert not list(tmp_path.glob("*.bak"))


def test_rendered_file_write_failure_cleans_staging_and_preserves_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "generated.md"
    destination.write_text("old", encoding="utf-8")
    artifact = rendered_artifact("generated.md", "test", "new")

    def fail_fsync(file_descriptor: int) -> None:
        raise OSError("disk flush failed")

    monkeypatch.setattr("rulecraft.fs.strategy.os.fsync", fail_fsync)

    with pytest.raises(SyncError, match="Cannot write rendered artifact"):
        SyncStrategy().materialize(artifact, destination, "copy")

    assert destination.read_text(encoding="utf-8") == "old"
    assert not list(tmp_path.glob(".generated.md-*.tmp"))


def test_materialize_wraps_destination_directory_creation_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "blocked" / "generated.md"
    artifact = rendered_artifact("blocked/generated.md", "test", "new")
    original_mkdir = Path.mkdir

    def fail_destination_parent(
        path: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False
    ) -> None:
        if path == destination.parent:
            raise PermissionError("access denied")
        original_mkdir(path, mode=mode, parents=parents, exist_ok=exist_ok)

    monkeypatch.setattr(Path, "mkdir", fail_destination_parent)

    with pytest.raises(SyncError, match="Cannot create destination directory.*access denied"):
        SyncStrategy().materialize(artifact, destination, "copy")

    assert not destination.parent.exists()


def test_remove_wraps_filesystem_error_for_managed_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "managed.md"
    destination.write_text("managed content", encoding="utf-8")
    original_unlink = Path.unlink

    def fail_destination_unlink(path: Path, missing_ok: bool = False) -> None:
        if path == destination:
            raise PermissionError("access denied")
        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", fail_destination_unlink)

    with pytest.raises(SyncError, match="Cannot remove managed artifact.*access denied"):
        SyncStrategy().remove(destination)

    assert destination.read_text(encoding="utf-8") == "managed content"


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


def test_hash_path_does_not_follow_external_file_symlink_in_directory(tmp_path: Path) -> None:
    root = tmp_path / "project"
    source = root / ".ai" / "skills" / "review"
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text("skill", encoding="utf-8")
    outside = tmp_path / "private.txt"
    outside.write_text("private external content", encoding="utf-8")
    try:
        (source / "external.txt").symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    digest = hash_path(source, allowed_root=root)

    assert digest is not None
    assert digest != hash_path(source)


@pytest.mark.parametrize("target_kind", ["inside", "outside"])
def test_hash_path_symlink_respects_allowed_root(tmp_path: Path, target_kind: str) -> None:
    root = tmp_path / "project"
    root.mkdir()
    target = root / "inside.txt" if target_kind == "inside" else tmp_path / "outside.txt"
    target.write_text("target data", encoding="utf-8")
    link = root / "linked.txt"
    try:
        link.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    digest = hash_path(link, allowed_root=root)

    if target_kind == "inside":
        assert digest == hash_path(target)
    else:
        assert digest is not None
        assert digest == hash_path(link, allowed_root=root)
        assert digest != hash_path(target)


def test_hash_path_dangling_symlink_remains_stable(tmp_path: Path) -> None:
    link = tmp_path / "missing.txt"
    try:
        link.symlink_to(tmp_path / "not-created.txt")
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    assert hash_path(link, allowed_root=tmp_path) == hash_path(link)


def test_hash_path_rejects_external_symlink_root_without_reading_target(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("private", encoding="utf-8")
    link = root / "linked-dir"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    digest = hash_path(link, allowed_root=root)

    assert digest is not None
    assert digest != hash_path(outside)
