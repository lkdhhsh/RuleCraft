# Diff Destination Symlink Read

## Background

The planner reports generated destinations that resolve outside the project through a symlink as conflicts. The `diff` command still attempted to read conflict destinations, which could expose external file contents in its output.

## Change

Diff generation now verifies the destination path is inside the project before reading it. Directory comparisons validate each discovered target file before inspection or reading.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 50 passed, 85.02% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
