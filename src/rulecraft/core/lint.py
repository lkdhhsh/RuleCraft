"""Static checks for RuleCraft configuration and shared assets."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path, PureWindowsPath

from rulecraft.core.models import Diagnostic, WorkspaceIR

_IGNORED_PARTS = {
    ".git",
    ".venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
}
_SUPPORTED_RULE_STRATEGIES = {
    "claude": frozenset({"inline", "import"}),
    "antigravity": frozenset({"rules_dir", "gemini_md"}),
}


def lint_workspace(workspace: WorkspaceIR) -> tuple[Diagnostic, ...]:
    """Return stable diagnostics for loaded workspace assets."""
    diagnostics: list[Diagnostic] = []
    config_path = workspace.root / "rulecraft.toml"
    for target_name, target_config in workspace.config.targets.items():
        supported_strategies = _SUPPORTED_RULE_STRATEGIES.get(target_name)
        strategy = target_config.rule_strategy
        if (
            strategy is not None
            and supported_strategies is not None
            and strategy not in supported_strategies
        ):
            diagnostics.append(
                Diagnostic(
                    level="ERROR",
                    code="INVALID_RULE_STRATEGY",
                    message=(
                        f"Unsupported {target_name.capitalize()} rule_strategy {strategy!r}. "
                        f"Supported values are {', '.join(sorted(supported_strategies))}."
                    ),
                    path=config_path,
                )
            )

    for rule in workspace.rules:
        for pattern in rule.globs:
            normalized = pattern.replace("\\", "/")
            if (
                normalized.startswith("/")
                or PureWindowsPath(normalized).drive
                or ".." in Path(normalized).parts
            ):
                diagnostics.append(
                    Diagnostic(
                        level="ERROR",
                        code="INVALID_GLOB",
                        message=f"Glob must be project-relative and cannot contain '..': {pattern}",
                        path=rule.source_path,
                    )
                )
                continue
            try:
                matches = _glob_matches(workspace.root, normalized)
            except (OSError, ValueError) as exc:
                diagnostics.append(
                    Diagnostic(
                        level="ERROR",
                        code="INVALID_GLOB",
                        message=f"Invalid glob {pattern!r}: {exc}",
                        path=rule.source_path,
                    )
                )
                continue
            if not matches:
                diagnostics.append(
                    Diagnostic(
                        level="WARNING",
                        code="GLOB_NO_MATCH",
                        message=f"Glob does not match any project files: {pattern}",
                        path=rule.source_path,
                    )
                )

    always_on = [rule for rule in workspace.rules if rule.always_apply]
    estimated_tokens = sum((len(rule.body.encode("utf-8")) + 3) // 4 for rule in always_on)
    budget = workspace.config.lint.max_always_on_tokens
    if estimated_tokens > budget:
        diagnostics.append(
            Diagnostic(
                level="WARNING",
                code="TOKEN_BUDGET_EXCEEDED",
                message=(
                    f"Always-on rules are estimated at {estimated_tokens} tokens, "
                    f"above the configured budget of {budget}."
                ),
                path=Path(workspace.config.project.source_dir) / "rules",
            )
        )
    return tuple(diagnostics)


def _glob_matches(root: Path, pattern: str) -> bool:
    resolved_root = root.resolve()
    for candidate in root.glob(pattern):
        try:
            relative = candidate.relative_to(root)
        except ValueError:
            continue
        try:
            resolved_candidate = candidate.resolve()
        except (OSError, RuntimeError) as exc:
            raise ValueError(f"Cannot resolve matched path {candidate}: {exc}") from exc
        if resolved_candidate.is_relative_to(resolved_root) and not _IGNORED_PARTS.intersection(
            relative.parts
        ):
            return True
    return False


def load_error_diagnostic(message: str, path: Path | None = None) -> Diagnostic:
    """Convert configuration and asset loader failures into lint diagnostics."""
    return Diagnostic(level="ERROR", code="INVALID_WORKSPACE", message=message, path=path)


def diagnostic_counts(diagnostics: Iterable[Diagnostic]) -> tuple[int, int]:
    """Return error and warning counts."""
    errors = warnings = 0
    for diagnostic in diagnostics:
        if diagnostic.level == "ERROR":
            errors += 1
        elif diagnostic.level == "WARNING":
            warnings += 1
    return errors, warnings
