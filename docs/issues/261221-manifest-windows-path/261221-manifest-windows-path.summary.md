# Manifest Windows Path Validation

## Background

Manifest destinations must remain relative to the project root. The planner rejected Windows drive-qualified paths, but manifest loading accepted paths such as `C:/outside.txt` and `C:outside.txt`. A crafted manifest could therefore direct prune operations outside the project root on Windows.

## Change

Manifest loading now rejects paths with a Windows drive, in addition to absolute POSIX paths and parent traversal. Regression tests cover both drive-absolute and drive-relative destinations.

## Validation

- `uv run pytest tests/unit/test_manifest.py tests/unit/test_sync.py tests/integration/test_cli_sync.py tests/integration/test_cli_phase3.py` — 17 passed.
- `uv run ruff check src/rulecraft/core/manifest.py tests/unit/test_manifest.py` — passed.
- `uv run mypy src/rulecraft tests/unit/test_manifest.py` — passed.
