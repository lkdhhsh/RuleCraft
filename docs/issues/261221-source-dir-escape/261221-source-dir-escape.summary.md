# Source Directory Path Escape

## Background

`project.source_dir` was required to be relative, but parent traversal and symlinked directories could still resolve it outside the project root. Windows drive-qualified relative paths were also accepted by the lexical check.

## Change

Workspace loading now rejects Windows drive-qualified source paths and verifies the resolved source directory remains within the project root. Resolution errors are reported as configuration errors.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 39 passed, 85.44% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
