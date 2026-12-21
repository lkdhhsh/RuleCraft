# Init Gitignore Encoding Preflight

## Background

`rulecraft init` read an existing `.gitignore` as UTF-8 after creating the starter config and directories. Invalid UTF-8 caused an uncaught decode error and left a partially initialized project.

## Change

The existing `.gitignore` is read and the desired manifest ignore entry is prepared before any initialization writes. Read and decode failures become a user-facing initialization error.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 66 passed, 86.06% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
