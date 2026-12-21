# Staged File Cleanup on Replacement Failure

## Background

Atomic replacement stages new content before moving the current destination to a backup. If moving the destination to the backup failed, the staged file was left behind. Cleanup could also be skipped when restoring a backup failed after the staged move failed.

## Change

The replacement failure handler now cleans the staged path in a `finally` block. Existing destinations are still restored when possible, and a backup is retained if restoration itself fails.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 58 passed, 85.77% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
