from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rulecraft.cli import app

runner = CliRunner()


def test_init_creates_config_and_manifest_ignore(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"])

    assert result.exit_code == 0
    assert 'mode = "symlink"' in (tmp_path / "rulecraft.toml").read_text(encoding="utf-8")
    assert (tmp_path / ".ai" / "rules").is_dir()
    assert (tmp_path / ".ai" / "skills").is_dir()
    assert ".rulecraft/manifest.json" in (tmp_path / ".gitignore").read_text(encoding="utf-8")


def test_init_rejects_non_utf8_gitignore_before_creating_project_files(tmp_path: Path) -> None:
    gitignore = tmp_path / ".gitignore"
    gitignore.write_bytes(b"existing rule \xff\n")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"])

    assert result.exit_code == 2
    assert "Cannot read .gitignore" in result.stdout
    assert not (tmp_path / "rulecraft.toml").exists()
    assert not (tmp_path / ".ai").exists()


def test_init_imports_legacy_instruction_files(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("Use focused tests.\n", encoding="utf-8")
    cursor_rule = tmp_path / ".cursor" / "rules" / "typing.mdc"
    cursor_rule.parent.mkdir(parents=True)
    cursor_rule.write_text(
        "---\ndescription: Python\nalwaysApply: false\n"
        "globs: [src/**/*.py]\n---\nUse type hints.\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    imported = tmp_path / ".ai" / "rules" / "imported-claude.md"
    imported_cursor = tmp_path / ".ai" / "rules" / "imported-typing.md"
    assert result.exit_code == 0
    assert imported.is_file()
    assert "Use focused tests." in imported.read_text(encoding="utf-8")
    imported_cursor_text = imported_cursor.read_text(encoding="utf-8")
    assert "Use type hints." in imported_cursor_text
    assert "always_apply: false" in imported_cursor_text
    assert "src/**/*.py" in imported_cursor_text


def test_init_import_rejects_cursor_rule_name_collisions_before_writing(tmp_path: Path) -> None:
    cursor_rules = tmp_path / ".cursor" / "rules"
    cursor_rules.mkdir(parents=True)
    (cursor_rules / "team-guidelines.mdc").write_text("First rule\n", encoding="utf-8")
    (cursor_rules / "team guidelines.mdc").write_text("Second rule\n", encoding="utf-8")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    assert result.exit_code == 2
    assert "map to the same rule file" in result.stdout
    assert not (tmp_path / "rulecraft.toml").exists()
    assert not (tmp_path / ".ai" / "rules" / "imported-team-guidelines.md").exists()


def test_init_import_rejects_legacy_file_symlink_outside_project(tmp_path: Path) -> None:
    outside_file = tmp_path.parent / f"{tmp_path.name}-outside-claude.md"
    outside_file.write_text("Private external instructions\n", encoding="utf-8")
    try:
        (tmp_path / "CLAUDE.md").symlink_to(outside_file)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    assert result.exit_code == 2
    assert "Import path escapes the project root" in result.stdout
    assert not (tmp_path / ".ai" / "rules" / "imported-claude.md").exists()
    assert not (tmp_path / "rulecraft.toml").exists()


def test_init_import_rejects_cursor_rules_directory_symlink_outside_project(tmp_path: Path) -> None:
    outside_dir = tmp_path.parent / f"{tmp_path.name}-outside-cursor-rules"
    outside_dir.mkdir()
    (outside_dir / "private.mdc").write_text("External cursor rule\n", encoding="utf-8")
    cursor_rules = tmp_path / ".cursor" / "rules"
    cursor_rules.parent.mkdir()
    try:
        cursor_rules.symlink_to(outside_dir, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    assert result.exit_code == 2
    assert "Import path escapes the project root" in result.stdout
    assert not (tmp_path / ".ai" / "rules" / "imported-private.md").exists()
    assert not (tmp_path / "rulecraft.toml").exists()


@pytest.mark.parametrize("link_name", [".gitignore", ".ai"])
def test_init_rejects_write_path_symlink_outside_project(tmp_path: Path, link_name: str) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside-init-{link_name.replace('.', '-')}"
    if link_name == ".gitignore":
        outside.write_text("keep this file unchanged\n", encoding="utf-8")
    else:
        outside.mkdir()
    try:
        (tmp_path / link_name).symlink_to(outside, target_is_directory=link_name == ".ai")
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"])

    assert result.exit_code == 2
    assert "Initialization path escapes the project root" in result.stdout
    assert not (tmp_path / "rulecraft.toml").exists()
    if link_name == ".gitignore":
        assert outside.read_text(encoding="utf-8") == "keep this file unchanged\n"
    else:
        assert list(outside.iterdir()) == []


def test_init_import_rejects_dangling_destination_symlink_outside_project(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("Use focused tests.\n", encoding="utf-8")
    rules_dir = tmp_path / ".ai" / "rules"
    rules_dir.mkdir(parents=True)
    outside_target = tmp_path.parent / f"{tmp_path.name}-missing-external-rule.md"
    destination = rules_dir / "imported-claude.md"
    try:
        destination.symlink_to(outside_target)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    assert result.exit_code == 2
    assert "Import path escapes the project root" in result.stdout
    assert not outside_target.exists()
    assert not (tmp_path / "rulecraft.toml").exists()


def test_init_import_rejects_invalid_cursor_frontmatter_before_writing(tmp_path: Path) -> None:
    cursor_rule = tmp_path / ".cursor" / "rules" / "broken.mdc"
    cursor_rule.parent.mkdir(parents=True)
    cursor_rule.write_text("---\ndescription: [broken\n---\ncontent\n", encoding="utf-8")

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    assert result.exit_code == 2
    assert "Invalid YAML frontmatter in import source" in result.stdout
    assert not (tmp_path / "rulecraft.toml").exists()


def test_init_import_rejects_invalid_cursor_metadata_types_before_writing(tmp_path: Path) -> None:
    cursor_rule = tmp_path / ".cursor" / "rules" / "invalid-types.mdc"
    cursor_rule.parent.mkdir(parents=True)
    cursor_rule.write_text(
        "---\ndescription: Python\nalwaysApply: false\nglobs: [42]\n---\ncontent\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["init", "--root", str(tmp_path), "--yes", "--import"])

    assert result.exit_code == 2
    assert "Cursor globs" in result.stdout
    assert not (tmp_path / "rulecraft.toml").exists()


def test_diff_does_not_read_destination_through_external_symlink(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"]).exit_code == 0
    (tmp_path / ".ai" / "rules" / "style.md").write_text(
        "---\nid: style\ntitle: Style\nalways_apply: true\n---\nExpected content\n",
        encoding="utf-8",
    )
    outside = tmp_path.parent / f"{tmp_path.name}-outside-cursor"
    (outside / "rules").mkdir(parents=True)
    (outside / "rules" / "style.mdc").write_text("Private external content\n", encoding="utf-8")
    try:
        (tmp_path / ".cursor").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["diff", "--root", str(tmp_path), "--target", "cursor"])

    assert result.exit_code == 2
    assert "Diff destination escapes the project root" in result.stdout
    assert "Private external content" not in result.stdout


def test_status_json_shows_create_without_writing(tmp_path: Path) -> None:
    runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"])

    result = runner.invoke(app, ["status", "--root", str(tmp_path), "--json"])

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload
    assert all(item["status"] == "CREATE" for item in payload)
    assert not (tmp_path / ".rulecraft" / "manifest.json").exists()


def test_diff_shows_source_update_after_sync(tmp_path: Path) -> None:
    runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"])
    rule = tmp_path / ".ai" / "rules" / "style.md"
    rule.write_text("---\nid: style\ntitle: Style\n---\nUse tabs.\n", encoding="utf-8")
    assert runner.invoke(app, ["sync", "--root", str(tmp_path), "--mode", "copy"]).exit_code == 0
    rule.write_text("---\nid: style\ntitle: Style\n---\nUse spaces.\n", encoding="utf-8")

    result = runner.invoke(app, ["diff", "--root", str(tmp_path), "--target", "claude"])

    assert result.exit_code == 0
    assert "-Use tabs." in result.stdout
    assert "+Use spaces." in result.stdout


def test_diff_shows_nested_skill_file_addition_update_and_removal(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"]).exit_code == 0
    skill_dir = tmp_path / ".ai" / "skills" / "review"
    skill_dir.mkdir(parents=True)
    entry_file = skill_dir / "SKILL.md"
    removed_file = skill_dir / "references" / "old.md"
    entry_file.write_text("---\nname: review\n---\nBefore\n", encoding="utf-8")
    removed_file.parent.mkdir()
    removed_file.write_text("Removed guidance\n", encoding="utf-8")
    assert runner.invoke(app, ["sync", "--root", str(tmp_path), "--mode", "copy"]).exit_code == 0

    entry_file.write_text("---\nname: review\n---\nAfter\n", encoding="utf-8")
    removed_file.unlink()
    added_file = skill_dir / "scripts" / "new.md"
    added_file.parent.mkdir()
    added_file.write_text("New guidance\n", encoding="utf-8")

    result = runner.invoke(app, ["diff", "--root", str(tmp_path), "--target", "claude"])

    assert result.exit_code == 0
    assert "+After" in result.stdout
    assert "-Before" in result.stdout
    assert "new.md" in result.stdout
    assert "+New guidance" in result.stdout
    assert "old.md" in result.stdout
    assert "-Removed guidance" in result.stdout


def test_lint_reports_unmatched_glob_and_strict_exit_code(tmp_path: Path) -> None:
    runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"])
    rule = tmp_path / ".ai" / "rules" / "style.md"
    rule.write_text(
        "---\nid: style\ntitle: Style\nglobs: [missing/**/*.py]\n---\nUse spaces.\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["lint", "--root", str(tmp_path), "--strict"])

    assert result.exit_code == 1
    assert "GLOB_NO_MATCH" in result.stdout


@pytest.mark.parametrize("pattern", ["C:/outside/**/*.py", "C:outside/**/*.py"])
def test_lint_rejects_windows_drive_qualified_glob(tmp_path: Path, pattern: str) -> None:
    assert runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"]).exit_code == 0
    rule = tmp_path / ".ai" / "rules" / "style.md"
    rule.write_text(
        f'---\nid: style\ntitle: Style\nglobs: ["{pattern}"]\n---\nUse spaces.\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["lint", "--root", str(tmp_path)])

    assert result.exit_code == 1
    assert "INVALID_GLOB" in result.stdout
    assert "project-relative" in result.stdout
    assert "Traceback" not in result.stdout


def test_lint_does_not_count_glob_symlink_escaping_project_root(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"]).exit_code == 0
    rule = tmp_path / ".ai" / "rules" / "style.md"
    rule.write_text(
        "---\nid: style\ntitle: Style\nglobs: [linked.py]\n---\nUse spaces.\n",
        encoding="utf-8",
    )
    outside_file = tmp_path.parent / f"{tmp_path.name}-outside.py"
    outside_file.write_text("external content\n", encoding="utf-8")
    link = tmp_path / "linked.py"
    try:
        link.symlink_to(outside_file)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["lint", "--root", str(tmp_path)])

    assert result.exit_code == 0
    assert "GLOB_NO_MATCH" in result.stdout


def test_lint_counts_glob_symlink_resolving_inside_project_root(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "--root", str(tmp_path), "--yes"]).exit_code == 0
    rule = tmp_path / ".ai" / "rules" / "style.md"
    rule.write_text(
        "---\nid: style\ntitle: Style\nglobs: [linked.py]\n---\nUse spaces.\n",
        encoding="utf-8",
    )
    source_file = tmp_path / "actual.py"
    source_file.write_text("value = 1\n", encoding="utf-8")
    try:
        (tmp_path / "linked.py").symlink_to(source_file)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    result = runner.invoke(app, ["lint", "--root", str(tmp_path)])

    assert result.exit_code == 0
    assert "GLOB_NO_MATCH" not in result.stdout


def test_lint_reports_invalid_workspace(tmp_path: Path) -> None:
    result = runner.invoke(app, ["lint", "--root", str(tmp_path)])

    assert result.exit_code == 1
    assert "INVALID_WORKSPACE" in result.stdout


@pytest.mark.parametrize(
    ("target", "strategy", "expected"),
    [
        ("claude", "unsupported", "Unsupported Claude rule_strategy"),
        ("antigravity", "unsupported", "Unsupported Antigravity rule_strategy"),
    ],
)
@pytest.mark.parametrize("command", ["sync", "status", "diff"])
def test_cli_reports_unsupported_target_rule_strategy(
    tmp_path: Path, target: str, strategy: str, expected: str, command: str
) -> None:
    (tmp_path / "rulecraft.toml").write_text(
        f'schema_version = "1"\n[targets.{target}]\nenabled = true\nrule_strategy = "{strategy}"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, [command, "--root", str(tmp_path)])

    assert result.exit_code == 2
    assert expected in result.stdout
    assert isinstance(result.exception, SystemExit)
    assert result.exception.code == 2


@pytest.mark.parametrize(
    ("target", "strategy"),
    [("claude", "unsupported"), ("antigravity", "unsupported")],
)
def test_lint_reports_unsupported_target_rule_strategy(
    tmp_path: Path, target: str, strategy: str
) -> None:
    (tmp_path / "rulecraft.toml").write_text(
        f'schema_version = "1"\n[targets.{target}]\nenabled = true\nrule_strategy = "{strategy}"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["lint", "--root", str(tmp_path)])

    assert result.exit_code == 1
    assert "INVALID_RULE_STRATEGY" in result.stdout
    assert "Supported values are" in result.stdout
