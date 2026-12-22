# RuleCraft

[简体中文](README.md) · **English**

**One source for AI coding-tool rules and skills.** RuleCraft keeps shared instructions in `.ai/` and synchronizes them to Cursor, Claude Code, Codex, and Antigravity.

> **Release status:** `0.1.0` is in preparation. Install from a local checkout until the package is published.

## Features

- Maintain Markdown rules and Skills in a single `.ai/` source directory.
- Synchronize content through built-in adapters for Cursor, Claude Code, Codex, and Antigravity.
- Detect drift with a manifest and protect files that were changed manually.
- Choose symlink, copy, or automatic fallback strategies.
- Preview and inspect changes with `status` and `diff`, and validate assets with `lint`.

## Requirements

Python 3.11 or newer.

## Quick start

After `0.1.0` is published to PyPI, install it with:

```bash
uv tool install rulecraft
```

Before the first release, install from source:

```bash
git clone https://github.com/lkdhhsh/RuleCraft.git
cd RuleCraft
uv tool install .
rulecraft init --yes
```

`init --yes` creates the project configuration and `.ai/` directories in the current directory. To import existing instruction files, run `rulecraft init --import`. This option automatically writes recognized `CLAUDE.md`, `AGENTS.md`, and Cursor `.mdc` rules into `.ai/rules/` without prompting for each file.

Create a rule at `.ai/rules/python.md`:

```markdown
---
id: python
title: Python conventions
always_apply: false
globs:
  - "src/**/*.py"
---

Use type annotations and keep functions focused.
```

Check the rules and preview the synchronization plan first. `lint`, `status`, `diff`, and `sync --dry-run` do not write target files. Apply the plan with `sync` after reviewing it:

```bash
rulecraft lint
rulecraft status
rulecraft diff
rulecraft sync --dry-run
rulecraft sync
```

The starter configuration enables Cursor, Claude Code, Codex, and Antigravity with `symlink` mode. Disable targets you do not use in `rulecraft.toml`, or override the configuration for one run with `--target` and `--mode`. If a conflict appears, inspect the destination with `rulecraft diff`. Use `rulecraft sync --force` only after confirming that replacing the manual changes is intended.

Imports retain Cursor `globs` and `alwaysApply` metadata. Existing `imported-*` destination files are skipped and are not overwritten.

## Commands

| Command | Description |
| --- | --- |
| `rulecraft init [--yes] [--import]` | Create project configuration and `.ai/` directories. |
| `rulecraft sync [--dry-run] [--force] [--target NAME] [--mode MODE]` | Synchronize enabled targets. |
| `rulecraft status [--json]` | Show planned actions without writing files. |
| `rulecraft diff [--target NAME]` | Show unified content differences. |
| `rulecraft lint [--strict]` | Check assets, globs, and the always-on token budget. |

The starter configuration enables all four adapters and defaults to `symlink`. Rendered aggregate files are regular files. Use `--mode auto` to enable copy fallback when the operating system blocks symlink creation.

## Development

```bash
uv sync --locked --dev
uv run pytest --cov=rulecraft --cov-fail-under=85
uv run ruff check .
uv run ruff format --check .
uv run mypy src/
```

See [the architecture notes](docs/MVP_ARCHITECTURE.md) for design details.

On Windows with Python 3.11, a project path containing non-ASCII characters can cause a `.pth` `UnicodeDecodeError` at Python startup. If this happens, use a non-editable install, then pass `--no-sync` to tool commands so uv does not recreate the editable install:

```bash
uv sync --locked --dev --no-editable
uv run --no-sync pytest --cov=rulecraft --cov-fail-under=85
```

## License

MIT. See [LICENSE](LICENSE).
