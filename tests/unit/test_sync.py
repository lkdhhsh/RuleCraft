from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rulecraft.adapters.antigravity import AntigravityAdapter
from rulecraft.adapters.base import mirror_artifact
from rulecraft.adapters.claude import ClaudeAdapter
from rulecraft.adapters.codex import CodexAdapter
from rulecraft.adapters.cursor import CursorAdapter
from rulecraft.cli import app
from rulecraft.core.engine import SyncEngine
from rulecraft.core.loader import load_workspace
from rulecraft.core.manifest import ManifestStore
from rulecraft.core.planner import Planner

runner = CliRunner()


def _write_project(root: Path, *, enabled: str = "all") -> None:
    targets = "" if enabled == "all" else f"\n[targets.{enabled}]\nenabled = true\n"
    if enabled == "all":
        targets = "\n".join(
            f"\n[targets.{name}]\nenabled = true\n"
            for name in ("cursor", "claude", "codex", "antigravity")
        )
    (root / "rulecraft.toml").write_text(
        'schema_version = "1"\n'
        f'[project]\nname = "demo"\nsource_dir = ".ai"\n'
        f'[sync]\nmode = "copy"\nprune = true\n{targets}',
        encoding="utf-8",
    )
    rule_path = root / ".ai" / "rules" / "python.md"
    rule_path.parent.mkdir(parents=True, exist_ok=True)
    rule_path.write_text(
        "---\n"
        "id: python\n"
        "title: Python rules\n"
        "description: Python guidance\n"
        "always_apply: true\n"
        "priority: 10\n"
        "---\n"
        "Use type annotations.\n",
        encoding="utf-8",
    )
    skill_dir = root / ".ai" / "skills" / "review"
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: review\ndescription: Review changes\n---\n# Review\n",
        encoding="utf-8",
    )


def _workspace(root: Path):
    return load_workspace(root)


def _adapters():
    return (CursorAdapter(), ClaudeAdapter(), CodexAdapter(), AntigravityAdapter())


def test_planner_generates_all_builtin_artifacts_and_merges_shared_skill(tmp_path: Path) -> None:
    _write_project(tmp_path)
    plan = Planner().plan(_workspace(tmp_path), _adapters())

    destinations = {action.dest_path.as_posix() for action in plan.actions}
    assert ".cursor/rules/python.mdc" in destinations
    assert "CLAUDE.md" in destinations
    assert "AGENTS.md" in destinations
    assert ".agents/rules/python.md" in destinations
    shared = next(
        action for action in plan.actions if action.dest_path.as_posix() == ".agents/skills/review"
    )
    assert shared.artifact is not None
    assert shared.artifact.owners == ("antigravity", "codex")


def test_sync_creates_manifest_and_second_run_is_idempotent(tmp_path: Path) -> None:
    _write_project(tmp_path)
    workspace = _workspace(tmp_path)
    engine = SyncEngine()

    first = engine.sync(workspace, _adapters(), mode="copy")
    second = engine.sync(_workspace(tmp_path), _adapters(), mode="copy")

    assert not first.conflicts
    assert (tmp_path / "CLAUDE.md").is_file()
    assert (tmp_path / ".rulecraft" / "manifest.json").is_file()
    assert all(action.action_type == "SKIP" for action in second.actions)
    manifest = ManifestStore(tmp_path).read()
    assert Path("CLAUDE.md") in manifest


def test_sync_detects_drift_and_force_replaces_it(tmp_path: Path) -> None:
    _write_project(tmp_path, enabled="claude")
    engine = SyncEngine()
    engine.sync(_workspace(tmp_path), _adapters(), mode="copy")
    destination = tmp_path / "CLAUDE.md"
    destination.write_text("manual edit\n", encoding="utf-8")

    conflict = engine.sync(_workspace(tmp_path), _adapters(), mode="copy")
    forced = engine.sync(_workspace(tmp_path), _adapters(), mode="copy", force=True)

    assert len(conflict.conflicts) == 1
    assert conflict.conflicts[0].dest_path == Path("CLAUDE.md")
    assert not forced.conflicts
    assert "manual edit" not in destination.read_text(encoding="utf-8")


def test_dry_run_does_not_write_files_or_manifest(tmp_path: Path) -> None:
    _write_project(tmp_path, enabled="cursor")

    result = SyncEngine().sync(_workspace(tmp_path), _adapters(), mode="copy", dry_run=True)

    assert result.dry_run is True
    assert not (tmp_path / ".cursor").exists()
    assert not (tmp_path / ".rulecraft").exists()
    assert any(action.action_type == "CREATE" for action in result.actions)


def test_sync_refuses_artifact_destination_through_symlinked_parent(tmp_path: Path) -> None:
    _write_project(tmp_path, enabled="cursor")
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    try:
        (tmp_path / ".cursor").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    result = SyncEngine().sync(_workspace(tmp_path), _adapters(), mode="copy")

    assert result.actions
    assert all(action.action_type == "CONFLICT" for action in result.actions)
    assert not (outside / "rules" / "python.mdc").exists()
    assert not (tmp_path / ".rulecraft" / "manifest.json").exists()


def test_planner_does_not_read_external_symlink_inside_destination_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_project(tmp_path, enabled="claude")
    source = tmp_path / ".ai" / "skills" / "review"
    source.mkdir(parents=True, exist_ok=True)
    (source / "SKILL.md").write_text(
        "---\nname: review\ndescription: Review code\n---\nsource skill\n", encoding="utf-8"
    )
    destination = tmp_path / "mirror"
    destination.mkdir()
    outside = tmp_path.parent / f"{tmp_path.name}-external-content.txt"
    outside.write_text("private", encoding="utf-8")
    try:
        (destination / "external.txt").symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    class DirectoryAdapter:
        name = "claude"

        def plan_artifacts(self, workspace, target_cfg):
            return [mirror_artifact("mirror", "claude", source)]

    original_read_bytes = Path.read_bytes

    def reject_external_reads(path: Path) -> bytes:
        if path.resolve() == outside.resolve():
            raise AssertionError("Planner read an external symlink target")
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", reject_external_reads)

    plan = Planner().plan(_workspace(tmp_path), (DirectoryAdapter(),))

    assert len(plan.actions) == 1
    assert plan.actions[0].action_type == "CONFLICT"


def test_prune_removes_orphaned_unmodified_artifact(tmp_path: Path) -> None:
    _write_project(tmp_path, enabled="claude")
    engine = SyncEngine()
    engine.sync(_workspace(tmp_path), _adapters(), mode="copy")
    config = tmp_path / "rulecraft.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("enabled = true", "enabled = false"),
        encoding="utf-8",
    )

    result = engine.sync(_workspace(tmp_path), _adapters(), mode="copy")

    assert not result.conflicts
    assert not (tmp_path / "CLAUDE.md").exists()
    assert ManifestStore(tmp_path).read() == {}


def test_target_scoped_sync_keeps_other_targets_and_manifest_entries(tmp_path: Path) -> None:
    _write_project(tmp_path)
    engine = SyncEngine()
    engine.sync(_workspace(tmp_path), _adapters(), mode="copy")

    result = engine.sync(_workspace(tmp_path), _adapters(), targets=("cursor",), mode="copy")

    assert not result.conflicts
    assert (tmp_path / "CLAUDE.md").is_file()
    assert Path("CLAUDE.md") in ManifestStore(tmp_path).read()
    assert all(
        "claude" not in action.artifact.owners for action in result.actions if action.artifact
    )


def test_cli_sync_returns_conflict_exit_code(tmp_path: Path) -> None:
    _write_project(tmp_path, enabled="claude")
    first = runner.invoke(app, ["sync", "--root", str(tmp_path), "--mode", "copy"])
    (tmp_path / "CLAUDE.md").write_text("manual edit\n", encoding="utf-8")

    second = runner.invoke(
        app, ["sync", "--root", str(tmp_path), "--target", "claude", "--mode", "copy"]
    )
    diff = runner.invoke(app, ["diff", "--root", str(tmp_path)])
    forced = runner.invoke(
        app,
        ["sync", "--root", str(tmp_path), "--target", "claude", "--mode", "copy", "--force"],
    )

    assert first.exit_code == 0
    assert second.exit_code == 1
    assert "CONFLICT" in second.stdout
    assert "rulecraft diff" in second.stdout
    assert "Repeat any" in second.stdout
    assert "`--root`" in second.stdout
    assert "`--target`" in second.stdout
    assert "`--mode`" in second.stdout
    assert "`--force`" in second.stdout
    assert diff.exit_code == 0
    assert "manual edit" in diff.stdout
    assert forced.exit_code == 0
    assert "manual edit" not in (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")


def test_manifest_is_valid_json_and_contains_shared_owners(tmp_path: Path) -> None:
    _write_project(tmp_path)
    SyncEngine().sync(_workspace(tmp_path), _adapters(), mode="copy")

    payload = json.loads((tmp_path / ".rulecraft" / "manifest.json").read_text(encoding="utf-8"))
    entry = next(
        item for item in payload["entries"] if item["dest_path"] == ".agents/skills/review"
    )
    assert entry["owners"] == ["antigravity", "codex"]
