# RuleCraft

[简体中文](README.zh-CN.md) · **English**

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

Install RuleCraft from a local checkout:

```bash
uv tool install .
rulecraft init --yes
```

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

Preview and inspect the synchronization plan, then apply it:

```bash
rulecraft lint
rulecraft status
rulecraft diff
rulecraft sync
```

`rulecraft init --import` imports existing `CLAUDE.md`, `AGENTS.md`, and Cursor `.mdc` files. Cursor `globs` and `alwaysApply` metadata are retained.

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

## License

MIT. See [LICENSE](LICENSE).
