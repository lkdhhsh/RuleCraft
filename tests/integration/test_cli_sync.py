from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from rulecraft.cli import app


def test_cli_sync_dry_run_then_apply(tmp_path: Path) -> None:
    (tmp_path / "rulecraft.toml").write_text(
        'schema_version = "1"\n'
        '[project]\nsource_dir = ".ai"\n'
        '[sync]\nmode = "copy"\nprune = true\n'
        "[targets.cursor]\nenabled = true\n",
        encoding="utf-8",
    )
    rule_path = tmp_path / ".ai" / "rules" / "style.md"
    rule_path.parent.mkdir(parents=True)
    rule_path.write_text(
        "---\nid: style\ntitle: Style\nalways_apply: true\n---\nBe consistent.\n",
        encoding="utf-8",
    )
    runner = CliRunner()

    dry_run = runner.invoke(app, ["sync", "--root", str(tmp_path), "--dry-run"])
    assert dry_run.exit_code == 0
    assert "CREATE" in dry_run.stdout
    assert not (tmp_path / ".cursor").exists()
    assert not (tmp_path / ".rulecraft").exists()

    applied = runner.invoke(app, ["sync", "--root", str(tmp_path)])

    assert applied.exit_code == 0
    assert (tmp_path / ".cursor" / "rules" / "style.mdc").is_file()
    assert (tmp_path / ".rulecraft" / "manifest.json").is_file()
