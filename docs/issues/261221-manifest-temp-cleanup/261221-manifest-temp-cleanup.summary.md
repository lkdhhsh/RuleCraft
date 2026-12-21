# Manifest Temporary File Cleanup

## Background

Manifest writes use a temporary file and atomic replacement. If writing, flushing, or syncing the temporary file failed before its path was recorded, the temporary file could remain in `.rulecraft`.

## Change

The temporary manifest path is recorded immediately after file creation so the existing error handler can remove it on write, flush, sync, or replace failures.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 61 passed, 85.97% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
