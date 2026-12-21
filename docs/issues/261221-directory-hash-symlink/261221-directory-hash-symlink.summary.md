# External Symlink in Directory Hash

## Background

Sync planning hashes existing directory destinations to detect drift. A file symlink nested in a directory could cause the hash operation to read content outside the project root.

## Change

Directory hashing accepts an optional allowed root. When scanning a sync destination, it hashes an external symlink by its link text without opening the target. Planner directory checks use this mode while source artifact hashing remains unchanged.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 56 passed, 85.27% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
