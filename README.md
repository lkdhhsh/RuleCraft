# RuleCraft

**One source for AI coding-tool rules and skills.** RuleCraft keeps shared instructions in `.ai/`
and synchronizes them to Cursor, Claude Code, Codex, and Antigravity.

**为 AI 编程工具统一管理规则与技能。** RuleCraft 将共享指令维护在 `.ai/` 中，并同步到 Cursor、Claude Code、Codex 和 Antigravity。

> Release preparation for `0.1.0` is in progress. / `0.1.0` 版本正在准备发布。

## Features / 功能

- A single `.ai/` source for Markdown rules and Skills. / 使用单一 `.ai/` 目录维护规则和技能。
- Built-in adapters for four coding tools. / 内置四种编程工具适配器。
- Manifest-based drift detection and conflict protection. / 基于 Manifest 检测漂移并保护手工修改。
- Symlink, copy, and automatic fallback strategies. / 支持符号链接、复制与自动降级策略。
- `init`, `sync`, `status`, `diff`, and `lint` commands. / 提供初始化、同步、状态、差异和体检命令。

## Requirements / 环境要求

Python 3.11 or newer. / Python 3.11 或更高版本。

## Quick start / 快速开始

Install from a local checkout while the `0.1.0` package is being prepared. / 发布前可从本地源码安装。

```bash
uv tool install .
rulecraft init --yes
```

Create a rule in `.ai/rules/python.md`. / 在 `.ai/rules/python.md` 中创建规则。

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

Preview, inspect, and apply the synchronization plan. / 预览、检查并执行同步计划。

```bash
rulecraft lint
rulecraft status
rulecraft diff
rulecraft sync
```

`rulecraft init --import` imports existing `CLAUDE.md`, `AGENTS.md`, and Cursor `.mdc` files.
Cursor `globs` and `alwaysApply` metadata are retained. / `rulecraft init --import` 可导入现有文件，并保留 Cursor 规则的 `globs` 和 `alwaysApply` 元数据。

## Commands / 命令

| Command / 命令 | Description / 说明 |
| --- | --- |
| `rulecraft init [--yes] [--import]` | Create project config and `.ai/` directories. / 创建配置和目录 |
| `rulecraft sync [--dry-run] [--force] [--target NAME] [--mode MODE]` | Synchronize enabled targets. / 同步启用的目标 |
| `rulecraft status [--json]` | Show planned actions without writing. / 查看计划，不写入文件 |
| `rulecraft diff [--target NAME]` | Show unified content differences. / 查看统一差异 |
| `rulecraft lint [--strict]` | Check assets, globs, and the always-on token budget. / 检查资产、Glob 和 Token 预算 |

The starter config enables all four adapters and defaults to `symlink`. Rendered aggregate files
are written as regular files. Use `--mode auto` for copy fallback when the operating system blocks
symlink creation. / 初始配置启用四种适配器并默认使用 `symlink`。聚合生成文件仍为普通文件。若系统禁止创建符号链接，可使用 `--mode auto` 启用复制降级。

## Development / 开发

```bash
uv sync --locked --dev
uv run pytest --cov=rulecraft --cov-fail-under=85
uv run ruff check .
uv run ruff format --check .
uv run mypy src/
```

See [the architecture notes](docs/MVP_ARCHITECTURE.md) for design details. / 设计说明参见[架构文档](docs/MVP_ARCHITECTURE.md)。

## License / 许可证

MIT. See [LICENSE](LICENSE). / MIT 许可证，详见 [LICENSE](LICENSE)。
