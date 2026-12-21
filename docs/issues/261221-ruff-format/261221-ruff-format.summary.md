# Ruff Formatting Check

## Background

The documented CI formatting gate failed because the Windows manifest regression test used a wrapped function signature that Ruff reformats onto one line.

## Change

Formatted `tests/unit/test_manifest.py` with the project’s configured Ruff formatter. Test behavior is unchanged.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 32 passed, 85.28% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed after the correction.
- `uv run mypy src/` — passed after the correction.
