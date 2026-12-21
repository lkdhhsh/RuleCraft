# Symlinked Destination Path Escape

## Background

Relative manifest paths and generated destinations could still resolve outside the project when an existing parent directory was a symlink. Sync writes or prune operations could then affect files outside the workspace.

## Change

Manifest reads and writes now verify resolved destinations remain under the project root. The planner reports generated destinations that resolve outside the root as conflicts, and the manifest file location itself is checked before reads or writes.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 35 passed, 85.56% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
