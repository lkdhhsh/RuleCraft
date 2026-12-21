# Legacy Import Symlink Escape

## Background

`rulecraft init --import` could follow `CLAUDE.md`, `AGENTS.md`, or Cursor rules symlinks to read files outside the project. Existing `.gitignore` or `.ai` symlinks could also redirect initialization writes outside the project. A rejected import source could leave a partially initialized project because validation happened after creating starter files.

## Change

Import source paths and initialization write targets are resolved and checked against the project root before initialization writes its config or directories. The import routine repeats its checks before reading candidates. Rejected paths leave the project uninitialized.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 47 passed, 85.86% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
