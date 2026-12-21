# Legacy Import Symlink Escape

## Background

`rulecraft init --import` could follow `CLAUDE.md`, `AGENTS.md`, or Cursor rules symlinks to read files outside the project. A rejected source could also leave a partially initialized project because import validation happened after creating the starter files.

## Change

Import source paths are resolved and checked against the project root before initialization writes its config or directories. The import routine repeats the checks before reading candidates.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 45 passed, 85.85% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
