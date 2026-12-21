# Configuration Symlink Outside Project

## Background

Workspace loading constrained the source directory and its assets to the project root, but it followed a `rulecraft.toml` symlink that resolved outside the project and read that external configuration.

## Change

`load_workspace` resolves the config path and rejects paths outside the project root before parsing the file. Resolution failures are reported as `ConfigLoadError`.

## Validation

- `uv run pytest --cov=rulecraft --cov-fail-under=85` — 65 passed, 86.02% coverage.
- `uv run ruff check .` — passed.
- `uv run ruff format --check .` — passed.
- `uv run mypy src/` — passed.
