"""Initial CLI entry point."""

import difflib
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, NoReturn

import typer
import yaml
from rich.console import Console
from rich.table import Table

from rulecraft.adapters.registry import AdapterRegistry
from rulecraft.core.engine import SyncEngine
from rulecraft.core.lint import diagnostic_counts, lint_workspace, load_error_diagnostic
from rulecraft.core.loader import load_workspace
from rulecraft.core.manifest import destination_is_within_root
from rulecraft.core.models import DesiredArtifact, Diagnostic
from rulecraft.core.planner import Planner, SyncPlan
from rulecraft.exceptions import AssetLoadError, RuleCraftError, SyncError

app = typer.Typer(
    help="Manage AI coding-tool rules and skills from a shared source.",
    invoke_without_command=True,
)


@app.callback()
def main(context: typer.Context) -> None:
    """Show command help when no command is selected."""
    if context.invoked_subcommand is None:
        typer.echo(context.get_help())


@app.command()
def sync(
    root: Path | None = typer.Option(  # noqa: B008
        None, "--root", help="Project directory."
    ),
    target: str | None = typer.Option(None, "--target", help="Sync one enabled target."),
    mode: Literal["auto", "copy", "symlink"] | None = typer.Option(
        None, "--mode", help="Override the configured file synchronization mode."
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show the plan without writing."),
    force: bool = typer.Option(False, "--force", help="Replace conflicting destination files."),
) -> None:
    """Generate and synchronize enabled tool configuration."""
    console = Console()
    try:
        workspace = load_workspace(root or Path.cwd())
        result = SyncEngine().sync(
            workspace,
            AdapterRegistry().all(),
            targets=(target,) if target else None,
            mode=mode,
            force=force,
            dry_run=dry_run,
        )
    except RuleCraftError as exc:
        console.print(f"[red]Error[/red] {exc}")
        raise typer.Exit(code=2) from exc

    if not result.actions:
        console.print("No enabled targets or artifacts to synchronize.")
        return
    labels = {
        "CREATE": "green",
        "UPDATE": "yellow",
        "SKIP": "dim",
        "CONFLICT": "red",
        "DELETE": "yellow",
    }
    for action in result.actions:
        console.print(
            f"[{labels[action.action_type]}]{action.action_type:8}[/{labels[action.action_type]}] "
            f"{action.dest_path}  {action.reason}"
        )
        for diagnostic in action.diagnostics:
            color = "red" if diagnostic.level == "ERROR" else "yellow"
            console.print(f"  [{color}]{diagnostic.level}[/{color}] {diagnostic.message}")
    if result.dry_run:
        console.print("Dry run complete. No files were written.")
    if result.conflicts:
        console.print(
            "Resolve conflicts by reviewing `rulecraft diff`. "
            "Repeat any `--root`, `--target`, or `--mode` options used for this sync. "
            "After confirming that overwriting manual changes is intended, "
            "rerun `rulecraft sync` with those same options plus `--force`."
        )
        raise typer.Exit(code=1)


@app.command()
def init(
    root: Path | None = typer.Option(None, "--root", help="Project directory."),  # noqa: B008
    import_existing: bool = typer.Option(False, "--import", help="Import existing rule files."),  # noqa: B008
    yes: bool = typer.Option(False, "--yes", help="Accept defaults without prompting."),  # noqa: B008
) -> None:
    """Create a RuleCraft project skeleton."""
    console = Console()
    project_root = (root or Path.cwd()).expanduser().resolve()
    config_path = project_root / "rulecraft.toml"
    try:
        _validate_init_paths(project_root)
    except RuleCraftError as exc:
        console.print(f"[red]Error[/red] Cannot initialize project: {exc}")
        raise typer.Exit(code=2) from exc
    if config_path.exists():
        console.print(f"[red]Error[/red] Configuration already exists: {config_path}")
        raise typer.Exit(code=2)
    if not yes and not typer.confirm(f"Initialize RuleCraft in {project_root}?", default=True):
        raise typer.Exit()
    try:
        _validate_init_paths(project_root)
        gitignore_content = _prepare_gitignore(project_root)
        prepared_imports = _prepare_imports(project_root) if import_existing else ()
        project_root.mkdir(parents=True, exist_ok=True)
        (project_root / ".ai" / "rules").mkdir(parents=True, exist_ok=True)
        (project_root / ".ai" / "skills").mkdir(parents=True, exist_ok=True)
        (project_root / ".rulecraft").mkdir(parents=True, exist_ok=True)
        config_path.write_text(_starter_config(), encoding="utf-8")
        ignore_path = project_root / ".gitignore"
        if gitignore_content is not None:
            ignore_path.write_text(gitignore_content, encoding="utf-8", newline="\n")
        if import_existing:
            for destination, content in prepared_imports:
                _ensure_import_path_within_root(destination, project_root)
                destination.write_text(content, encoding="utf-8")
            console.print(f"Imported {len(prepared_imports)} existing rule file(s).")
    except (OSError, RuleCraftError) as exc:
        console.print(f"[red]Error[/red] Cannot initialize project: {exc}")
        raise typer.Exit(code=2) from exc
    console.print(f"Initialized RuleCraft in {project_root}")


@app.command()
def status(
    root: Path | None = typer.Option(None, "--root", help="Project directory."),  # noqa: B008
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),  # noqa: B008
) -> None:
    """Show planned synchronization status without changing files."""
    try:
        plan = _plan(root)
    except RuleCraftError as exc:
        _show_error(exc)
    if json_output:
        Console().print_json(
            json.dumps(
                [
                    {
                        "status": action.action_type,
                        "path": action.dest_path.as_posix(),
                        "reason": action.reason,
                        "owners": list(action.artifact.owners) if action.artifact else [],
                    }
                    for action in plan.actions
                ],
                ensure_ascii=False,
            )
        )
    else:
        table = Table("Status", "Path", "Details")
        for action in plan.actions:
            table.add_row(action.action_type, action.dest_path.as_posix(), action.reason)
        Console().print(table)
    if any(action.action_type == "CONFLICT" for action in plan.actions):
        raise typer.Exit(code=1)


@app.command()
def diff(
    root: Path | None = typer.Option(None, "--root", help="Project directory."),  # noqa: B008
    target: str | None = typer.Option(None, "--target", help="Show one enabled target."),  # noqa: B008
) -> None:
    """Show unified diffs for artifacts that need synchronization."""
    try:
        plan = _plan(root, target=target)
    except RuleCraftError as exc:
        _show_error(exc)
    console = Console()
    emitted = False
    try:
        for action in plan.actions:
            artifact = action.artifact
            if artifact is None or action.action_type == "SKIP":
                continue
            for name, old, new in _artifact_diffs(plan.root, action.dest_path, artifact):
                diff_lines = list(
                    difflib.unified_diff(
                        old,
                        new,
                        fromfile=f"a/{name}",
                        tofile=f"b/{name}",
                        lineterm="",
                    )
                )
                if diff_lines:
                    console.print("\n".join(diff_lines))
                    emitted = True
    except RuleCraftError as exc:
        _show_error(exc)
    if not emitted:
        console.print("No content differences found.")


@app.command()
def lint(
    root: Path | None = typer.Option(None, "--root", help="Project directory."),  # noqa: B008
    strict: bool = typer.Option(False, "--strict", help="Treat warnings as failures."),  # noqa: B008
) -> None:
    """Validate configuration and shared rules and skills."""
    diagnostics: tuple[Diagnostic, ...]
    try:
        workspace = load_workspace(root or Path.cwd())
    except RuleCraftError as exc:
        diagnostics = (load_error_diagnostic(str(exc)),)
    else:
        diagnostics = lint_workspace(workspace)
    console = Console()
    if diagnostics:
        for diagnostic in diagnostics:
            _print_diagnostic(console, diagnostic)
    else:
        console.print("[green]No issues found.[/green]")
    errors, warnings = diagnostic_counts(diagnostics)
    console.print(f"Lint finished with {errors} error(s) and {warnings} warning(s).")
    if errors or (strict and warnings):
        raise typer.Exit(code=1)


def _plan(root: Path | None, *, target: str | None = None) -> SyncPlan:
    workspace = load_workspace(root or Path.cwd())
    return Planner().plan(
        workspace,
        AdapterRegistry().all(),
        targets=(target,) if target else None,
    )


def _show_error(error: RuleCraftError) -> NoReturn:
    Console().print(f"[red]Error[/red] {error}")
    raise typer.Exit(code=2) from error


def _starter_config() -> str:
    return (
        'schema_version = "1"\n\n'
        '[project]\nsource_dir = ".ai"\n\n'
        '[sync]\nmode = "symlink"\nprune = true\n\n'
        "[targets.cursor]\nenabled = true\n\n"
        "[targets.claude]\nenabled = true\n\n"
        "[targets.codex]\nenabled = true\n\n"
        '[targets.antigravity]\nenabled = true\nrule_strategy = "rules_dir"\n\n'
        "[lint]\nmax_always_on_tokens = 2500\n"
    )


def _prepare_imports(root: Path) -> tuple[tuple[Path, str], ...]:
    """Validate and render legacy imports before initialization writes project files."""
    rules_dir = root / ".ai" / "rules"
    candidates = [root / "CLAUDE.md", root / "AGENTS.md"]
    cursor_rules = root / ".cursor" / "rules"
    _ensure_import_path_within_root(cursor_rules, root)
    if cursor_rules.is_dir():
        candidates.extend(sorted(cursor_rules.glob("*.mdc")))
    prepared: list[tuple[Path, str]] = []
    planned_destinations: dict[Path, Path] = {}
    for source in candidates:
        _ensure_import_path_within_root(source, root)
        if not source.is_file():
            continue
        slug = re.sub(r"[^a-z0-9-]+", "-", source.stem.casefold()).strip("-") or "imported"
        destination = rules_dir / f"imported-{slug}.md"
        _ensure_import_path_within_root(destination, root)
        if destination.exists() or destination.is_symlink():
            continue
        previous_source = planned_destinations.get(destination)
        if previous_source is not None:
            raise AssetLoadError(
                f"Import sources {previous_source} and {source} map to the same rule file "
                f"{destination}"
            )
        try:
            body = source.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise AssetLoadError(f"Cannot read import source {source}: {exc}") from exc
        metadata: dict[str, object] = {}
        if source.suffix == ".mdc" and body.startswith("---"):
            frontmatter_match = re.match(
                r"\A---\s*\r?\n(?P<metadata>.*?)\r?\n---\s*(?:\r?\n|\Z)",
                body,
                re.DOTALL,
            )
            if frontmatter_match is not None:
                try:
                    parsed_metadata = yaml.safe_load(frontmatter_match.group("metadata"))
                except yaml.YAMLError as exc:
                    raise AssetLoadError(
                        f"Invalid YAML frontmatter in import source {source}: {exc}"
                    ) from exc
                if isinstance(parsed_metadata, dict):
                    metadata = parsed_metadata
                elif parsed_metadata is not None:
                    raise AssetLoadError(
                        f"YAML frontmatter in import source {source} must be a mapping"
                    )
                body = body[frontmatter_match.end() :]
        description = metadata.get("description")
        if description is not None and not isinstance(description, str):
            raise AssetLoadError(f"Cursor rule description in {source} must be a string")
        always_apply = metadata.get("alwaysApply", True)
        if not isinstance(always_apply, bool):
            raise AssetLoadError(f"Cursor alwaysApply in {source} must be a boolean")
        raw_globs = metadata.get("globs")
        if isinstance(raw_globs, str):
            imported_globs: list[str] | None = [raw_globs]
        elif isinstance(raw_globs, list) and all(isinstance(item, str) for item in raw_globs):
            imported_globs = raw_globs
        elif raw_globs is None:
            imported_globs = None
        else:
            raise AssetLoadError(f"Cursor globs in {source} must be a string or list of strings")
        title = description or source.stem.replace("_", " ").replace("-", " ")
        rule_metadata: dict[str, object] = {
            "id": f"imported-{slug}",
            "title": f"Imported {title}",
            "always_apply": always_apply,
        }
        if imported_globs is not None:
            rule_metadata["globs"] = imported_globs
        frontmatter = (
            "---\n" + yaml.safe_dump(rule_metadata, allow_unicode=True, sort_keys=False) + "---\n\n"
        )
        prepared.append((destination, frontmatter + body))
        planned_destinations[destination] = source
    return tuple(prepared)


def _prepare_gitignore(root: Path) -> str | None:
    """Read and prepare the manifest ignore entry before initialization writes files."""
    ignore_path = root / ".gitignore"
    ignore_line = ".rulecraft/manifest.json"
    if not ignore_path.exists():
        return ignore_line + "\n"
    try:
        existing = ignore_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise AssetLoadError(f"Cannot read .gitignore at {ignore_path}: {exc}") from exc
    if ignore_line in existing.splitlines():
        return None
    separator = "\n" if existing and not existing.endswith(("\n", "\r")) else ""
    return f"{existing}{separator}{ignore_line}\n"


def _validate_init_paths(root: Path) -> None:
    """Reject initialization paths that resolve outside the project before writing."""
    paths = (
        root / "rulecraft.toml",
        root / ".gitignore",
        root / ".ai",
        root / ".ai" / "rules",
        root / ".ai" / "skills",
        root / ".rulecraft",
    )
    for path in paths:
        try:
            resolved_path = path.resolve()
        except (OSError, RuntimeError) as exc:
            raise AssetLoadError(f"Cannot resolve initialization path {path}: {exc}") from exc
        if not resolved_path.is_relative_to(root):
            raise AssetLoadError(f"Initialization path escapes the project root: {path}")


def _ensure_import_path_within_root(path: Path, root: Path) -> None:
    try:
        resolved_path = path.resolve()
    except (OSError, RuntimeError) as exc:
        raise AssetLoadError(f"Cannot resolve import source {path}: {exc}") from exc
    if not resolved_path.is_relative_to(root):
        raise AssetLoadError(f"Import path escapes the project root: {path}")


def _artifact_diffs(
    root: Path, destination: Path, artifact: DesiredArtifact
) -> list[tuple[str, Sequence[str], Sequence[str]]]:
    """Build per-file line sequences for rendered and mirrored artifacts."""
    if not destination_is_within_root(root, destination):
        raise SyncError(f"Diff destination escapes the project root: {destination}")
    target = root / destination
    if artifact.content is not None:
        expected = artifact.content.decode("utf-8", errors="replace").splitlines()
        actual = (
            target.read_text(encoding="utf-8", errors="replace").splitlines()
            if target.is_file()
            else []
        )
        return [(destination.as_posix(), actual, expected)]
    source = artifact.source_path
    if source is None:
        return []
    if source.is_file():
        expected = source.read_text(encoding="utf-8", errors="replace").splitlines()
        actual = (
            target.read_text(encoding="utf-8", errors="replace").splitlines()
            if target.is_file()
            else []
        )
        return [(destination.as_posix(), actual, expected)]
    result: list[tuple[str, Sequence[str], Sequence[str]]] = []
    source_files = {path.relative_to(source) for path in source.rglob("*") if path.is_file()}
    target_files: set[Path] = set()
    if target.is_dir() and not target.is_symlink():
        for path in target.rglob("*"):
            relative = path.relative_to(target)
            if not destination_is_within_root(root, destination / relative):
                raise SyncError(
                    f"Diff destination escapes the project root: {destination / relative}"
                )
            if path.is_file():
                target_files.add(relative)
    elif target.is_symlink():
        target_files = source_files
    for relative in sorted(source_files | target_files, key=lambda path: path.as_posix()):
        source_file = source / relative
        target_file = target / relative
        if not destination_is_within_root(root, destination / relative):
            raise SyncError(f"Diff destination escapes the project root: {destination / relative}")
        expected = (
            source_file.read_text(encoding="utf-8", errors="replace").splitlines()
            if source_file.is_file()
            else []
        )
        actual = (
            target_file.read_text(encoding="utf-8", errors="replace").splitlines()
            if target_file.is_file()
            else []
        )
        result.append(((destination / relative).as_posix(), actual, expected))
    return result


def _print_diagnostic(console: Console, diagnostic: Diagnostic) -> None:
    color = "red" if diagnostic.level == "ERROR" else "yellow"
    location = f" {diagnostic.path}" if diagnostic.path else ""
    console.print(
        f"[{color}]{diagnostic.level}[/{color}] {diagnostic.code}{location}  {diagnostic.message}"
    )
