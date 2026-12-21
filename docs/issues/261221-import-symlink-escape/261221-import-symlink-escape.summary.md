# Legacy Import Symlink Escape

## Background

`rulecraft init --import` could follow `CLAUDE.md`, `AGENTS.md`, or Cursor rules symlinks to read files outside the project. Existing `.gitignore` or `.ai` symlinks could also redirect initialization writes outside the project. A rejected import source could leave a partially initialized project because validation happened after creating starter files.

## Change

Import source paths and generated rule destinations are resolved and checked against the project root before initialization writes its config or directories. Legacy files are read and Cursor frontmatter is parsed during preflight. Invalid YAML, unreadable input, or unsafe destinations abort initialization without creating the project skeleton.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 49 passed, 85.67% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
