from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from rulecraft.cli import app
from rulecraft.core.loader import load_config, load_workspace
from rulecraft.exceptions import AssetLoadError, ConfigLoadError

runner = CliRunner()


def _write_project(root: Path) -> None:
    (root / "rulecraft.toml").write_text(
        'schema_version = "1"\n'
        '\n[project]\nname = "demo"\nsource_dir = ".ai"\n'
        '\n[sync]\nmode = "copy"\nprune = true\n'
        "\n[targets.cursor]\nenabled = true\n",
        encoding="utf-8",
    )


def test_load_config_applies_defaults_and_parses_targets(tmp_path: Path) -> None:
    _write_project(tmp_path)

    config = load_config(tmp_path / "rulecraft.toml")

    assert config.project.name == "demo"
    assert config.sync.mode == "copy"
    assert config.targets["cursor"].enabled is True
    assert config.lint.max_always_on_tokens == 2500


def test_load_config_defaults_to_symlink_mode(tmp_path: Path) -> None:
    config_path = tmp_path / "rulecraft.toml"
    config_path.write_text('schema_version = "1"\n', encoding="utf-8")

    config = load_config(config_path)

    assert config.sync.mode == "symlink"


def test_load_config_rejects_unknown_fields(tmp_path: Path) -> None:
    config_path = tmp_path / "rulecraft.toml"
    config_path.write_text('schema_version = "1"\nunknown = true\n', encoding="utf-8")

    with pytest.raises(ConfigLoadError, match="Invalid configuration"):
        load_config(config_path)


def test_load_config_reports_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigLoadError, match="Cannot read configuration"):
        load_config(tmp_path / "missing.toml")


def test_load_config_reports_path_resolution_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "rulecraft.toml"
    original_resolve = Path.resolve

    def fail_config_resolution(path: Path, *args: object, **kwargs: object) -> Path:
        if path == config_path:
            raise OSError("permission denied")
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", fail_config_resolution)

    with pytest.raises(ConfigLoadError, match="Cannot resolve configuration path"):
        load_config(config_path)


def test_load_config_reports_invalid_toml(tmp_path: Path) -> None:
    config_path = tmp_path / "rulecraft.toml"
    config_path.write_text("[project\n", encoding="utf-8")

    with pytest.raises(ConfigLoadError, match="Invalid TOML"):
        load_config(config_path)


def test_load_workspace_reports_project_root_resolution_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_resolve = Path.resolve

    def fail_project_root_resolution(path: Path, *args: object, **kwargs: object) -> Path:
        if path == tmp_path:
            raise RuntimeError("symlink loop")
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", fail_project_root_resolution)

    with pytest.raises(ConfigLoadError, match="Cannot resolve project root"):
        load_workspace(tmp_path)


def test_load_workspace_rejects_config_symlink_outside_project(tmp_path: Path) -> None:
    outside_config = tmp_path.parent / f"{tmp_path.name}-external-config.toml"
    outside_config.write_text('schema_version = "1"\n', encoding="utf-8")
    try:
        (tmp_path / "rulecraft.toml").symlink_to(outside_config)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    with pytest.raises(ConfigLoadError, match="must resolve within the project root"):
        load_workspace(tmp_path)


def test_load_workspace_parses_rules_and_skill_files(tmp_path: Path) -> None:
    _write_project(tmp_path)
    rule_path = tmp_path / ".ai" / "rules" / "backend" / "python.md"
    rule_path.parent.mkdir(parents=True)
    rule_path.write_text(
        "---\n"
        "id: python-backend\n"
        "title: Python backend\n"
        "description: Backend rules\n"
        "always_apply: false\n"
        "globs:\n  - 'src/**/*.py'\n"
        "priority: 10\n"
        "targets: [cursor, codex]\n"
        "---\n"
        "Use type annotations.\n",
        encoding="utf-8",
    )
    skill_dir = tmp_path / ".ai" / "skills" / "review"
    (skill_dir / "scripts").mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: review\ndescription: Review code\nversion: '0.1.0'\n---\n# Review\n",
        encoding="utf-8",
    )
    (skill_dir / "scripts" / "check.py").write_text("print('ok')\n", encoding="utf-8")

    workspace = load_workspace(tmp_path)

    assert len(workspace.rules) == 1
    assert workspace.rules[0].id == "python-backend"
    assert workspace.rules[0].globs == ("src/**/*.py",)
    assert "Use type annotations." in workspace.rules[0].body
    assert len(workspace.skills) == 1
    assert workspace.skills[0].name == "review"
    assert workspace.skills[0].extra_files == (skill_dir / "scripts" / "check.py",)
    assert len(workspace.skills[0].content_hash) == 64


def test_load_workspace_rejects_duplicate_rule_ids(tmp_path: Path) -> None:
    _write_project(tmp_path)
    rules_root = tmp_path / ".ai" / "rules"
    rules_root.mkdir(parents=True)
    for filename in ("one.md", "two.md"):
        (rules_root / filename).write_text(
            "---\nid: duplicate\ntitle: Duplicate\n---\nBody\n",
            encoding="utf-8",
        )

    with pytest.raises(AssetLoadError, match="Duplicate rule id"):
        load_workspace(tmp_path)


def test_load_workspace_reports_invalid_frontmatter(tmp_path: Path) -> None:
    _write_project(tmp_path)
    rules_root = tmp_path / ".ai" / "rules"
    rules_root.mkdir(parents=True)
    (rules_root / "invalid.md").write_text("No frontmatter\n", encoding="utf-8")

    with pytest.raises(AssetLoadError, match="must start with YAML frontmatter"):
        load_workspace(tmp_path)


def test_load_workspace_reports_invalid_yaml(tmp_path: Path) -> None:
    _write_project(tmp_path)
    rules_root = tmp_path / ".ai" / "rules"
    rules_root.mkdir(parents=True)
    (rules_root / "invalid.md").write_text("---\nid: [broken\n---\n", encoding="utf-8")

    with pytest.raises(AssetLoadError, match="Invalid YAML frontmatter"):
        load_workspace(tmp_path)


def test_load_workspace_requires_skill_name_to_match_directory(tmp_path: Path) -> None:
    _write_project(tmp_path)
    skill_dir = tmp_path / ".ai" / "skills" / "folder-name"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: other-name\n---\n", encoding="utf-8")

    with pytest.raises(AssetLoadError, match="must match its directory name"):
        load_workspace(tmp_path)


def test_load_workspace_rejects_absolute_source_dir(tmp_path: Path) -> None:
    config_path = tmp_path / "rulecraft.toml"
    absolute_source = tmp_path.parent.as_posix()
    config_path.write_text(
        f'schema_version = "1"\n[project]\nsource_dir = "{absolute_source}"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigLoadError, match="must be relative"):
        load_workspace(tmp_path)


@pytest.mark.parametrize("source_dir", ["C:outside", "C:/outside"])
def test_load_workspace_rejects_windows_drive_source_dir(tmp_path: Path, source_dir: str) -> None:
    config_path = tmp_path / "rulecraft.toml"
    config_path.write_text(
        f'schema_version = "1"\n[project]\nsource_dir = "{source_dir}"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigLoadError, match="must be relative"):
        load_workspace(tmp_path)


def test_load_workspace_rejects_source_dir_parent_traversal(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    config_path = tmp_path / "rulecraft.toml"
    config_path.write_text(
        f'schema_version = "1"\n[project]\nsource_dir = "../{outside.name}"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigLoadError, match="resolve within the project root"):
        load_workspace(tmp_path)


def test_load_workspace_rejects_source_dir_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    source_link = tmp_path / "shared-assets"
    try:
        source_link.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    config_path = tmp_path / "rulecraft.toml"
    config_path.write_text(
        'schema_version = "1"\n[project]\nsource_dir = "shared-assets"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigLoadError, match="resolve within the project root"):
        load_workspace(tmp_path)


@pytest.mark.parametrize("asset_kind", ["rules", "skills"])
def test_load_workspace_rejects_asset_root_symlink_escape(tmp_path: Path, asset_kind: str) -> None:
    _write_project(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-outside-{asset_kind}"
    outside.mkdir()
    asset_root = tmp_path / ".ai" / asset_kind
    asset_root.parent.mkdir(parents=True)
    try:
        asset_root.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlink creation is unavailable: {exc}")

    with pytest.raises(AssetLoadError, match="escapes the project root"):
        load_workspace(tmp_path)


def test_load_workspace_rejects_rule_file_symlink_escape(tmp_path: Path) -> None:
    _write_project(tmp_path)
    rules_root = tmp_path / ".ai" / "rules"
    rules_root.mkdir(parents=True)
    outside_rule = tmp_path.parent / f"{tmp_path.name}-outside-rule.md"
    outside_rule.write_text("---\nid: outside\ntitle: Outside\n---\n", encoding="utf-8")
    try:
        (rules_root / "outside.md").symlink_to(outside_rule)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    with pytest.raises(AssetLoadError, match="escapes the project root"):
        load_workspace(tmp_path)


def test_load_workspace_rejects_skill_attachment_symlink_escape(tmp_path: Path) -> None:
    _write_project(tmp_path)
    skill_dir = tmp_path / ".ai" / "skills" / "review"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: review\ndescription: Review code\n---\n", encoding="utf-8"
    )
    outside_file = tmp_path.parent / f"{tmp_path.name}-outside-attachment.txt"
    outside_file.write_text("external data\n", encoding="utf-8")
    try:
        (skill_dir / "attachment.txt").symlink_to(outside_file)
    except OSError as exc:
        pytest.skip(f"File symlink creation is unavailable: {exc}")

    with pytest.raises(AssetLoadError, match="escapes the project root"):
        load_workspace(tmp_path)


@pytest.mark.parametrize("asset_kind", ["rules", "skills"])
def test_load_workspace_wraps_asset_directory_scan_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, asset_kind: str
) -> None:
    _write_project(tmp_path)
    (tmp_path / ".ai" / asset_kind).mkdir(parents=True)
    if asset_kind == "rules":
        original_scan = Path.rglob

        def fail_rule_scan(path: Path, pattern: str):
            if path == tmp_path / ".ai" / "rules":
                raise PermissionError("rule directory is unreadable")
            return original_scan(path, pattern)

        monkeypatch.setattr(Path, "rglob", fail_rule_scan)
        expected_message = "Cannot scan rule assets"
    else:
        original_iterdir = Path.iterdir

        def fail_skill_scan(path: Path):
            if path == tmp_path / ".ai" / "skills":
                raise PermissionError("skill directory is unreadable")
            return original_iterdir(path)

        monkeypatch.setattr(Path, "iterdir", fail_skill_scan)
        expected_message = "Cannot scan skill assets"

    with pytest.raises(AssetLoadError, match=expected_message):
        load_workspace(tmp_path)


def test_load_workspace_wraps_recursive_skill_scan_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_project(tmp_path)
    skill_dir = tmp_path / ".ai" / "skills" / "review"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: review\ndescription: Review code\n---\n", encoding="utf-8"
    )
    original_scan = Path.rglob

    def fail_skill_scan(path: Path, pattern: str):
        if path == skill_dir:
            raise PermissionError("skill contents are unreadable")
        return original_scan(path, pattern)

    monkeypatch.setattr(Path, "rglob", fail_skill_scan)

    with pytest.raises(AssetLoadError, match="Cannot scan skill assets"):
        load_workspace(tmp_path)


def test_cli_displays_help() -> None:
    result = runner.invoke(app, [])

    assert result.exit_code == 0
    assert "Manage AI coding-tool rules and skills" in result.stdout
