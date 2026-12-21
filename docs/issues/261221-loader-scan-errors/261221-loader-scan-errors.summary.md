# Asset Directory Scan Errors

## Background

Rule and skill file reads are converted into `AssetLoadError`, but errors raised while enumerating asset directories could escape the loader as raw `OSError` exceptions.

## Change

Rule root, skill root, and per-skill recursive scans now wrap filesystem enumeration failures as `AssetLoadError` with the scanned path in the message.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 64 passed, 86.12% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
