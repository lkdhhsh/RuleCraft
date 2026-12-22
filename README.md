# RuleCraft

[English](README.en.md) · **简体中文**

**统一管理 AI 编程工具规则与技能。** RuleCraft 将共享指令维护在 `.ai/` 中，并同步到 Cursor、Claude Code、Codex 和 Antigravity。

> **发布状态：** `0.1.0` 正在准备中。正式发布前，请从本地源码安装。

## 功能

- 在单一 `.ai/` 源目录中维护 Markdown 规则和技能。
- 通过内置适配器同步到 Cursor、Claude Code、Codex 和 Antigravity。
- 使用 Manifest 检测漂移，并保护被手动修改的文件。
- 支持符号链接、复制和自动降级策略。
- 使用 `status` 和 `diff` 预览、检查变更，使用 `lint` 校验资源。

## 环境要求

Python 3.11 或更高版本。

## 快速开始

PyPI 发布 `0.1.0` 后，可直接安装：

```bash
uv tool install rulecraft
```

发布前，从源码安装：

```bash
git clone https://github.com/lkdhhsh/RuleCraft.git
cd RuleCraft
uv tool install .
rulecraft init --yes
```

`init --yes` 会在当前目录创建配置和 `.ai/` 目录。若要导入现有指令文件，使用 `rulecraft init --import`。此选项会自动把识别到的 `CLAUDE.md`、`AGENTS.md` 和 Cursor `.mdc` 规则写入 `.ai/rules/`，不会逐条询问确认。

在 `.ai/rules/python.md` 中创建一条规则：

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

先检查规则并预览同步计划。`lint`、`status`、`diff` 和 `sync --dry-run` 不会写入目标文件，确认计划后再执行同步：

```bash
rulecraft lint
rulecraft status
rulecraft diff
rulecraft sync --dry-run
rulecraft sync
```

初始化配置默认启用 Cursor、Claude Code、Codex 和 Antigravity，并使用 `symlink` 模式。可在 `rulecraft.toml` 中关闭不需要的目标，或在同步时使用 `--target` 与 `--mode` 覆盖配置。发生冲突时先用 `rulecraft diff` 检查目标文件。只有确认覆盖手工修改后，才使用 `rulecraft sync --force`。

导入会保留 Cursor 规则中的 `globs` 与 `alwaysApply` 元数据。已有的 `imported-*` 目标文件会跳过，不会覆盖。

## 命令

| 命令 | 说明 |
| --- | --- |
| `rulecraft init [--yes] [--import]` | 创建项目配置和 `.ai/` 目录。 |
| `rulecraft sync [--dry-run] [--force] [--target NAME] [--mode MODE]` | 同步已启用的目标。 |
| `rulecraft status [--json]` | 查看计划执行的操作，不写入文件。 |
| `rulecraft diff [--target NAME]` | 查看统一格式的内容差异。 |
| `rulecraft lint [--strict]` | 检查资源、Glob 和始终应用规则的 Token 预算。 |

初始配置会启用四种适配器，并默认使用 `symlink`。渲染后的聚合文件仍是普通文件。如果操作系统禁止创建符号链接，可使用 `--mode auto` 启用复制降级。

## 开发

```bash
uv sync --locked --dev
uv run pytest --cov=rulecraft --cov-fail-under=85
uv run ruff check .
uv run ruff format --check .
uv run mypy src/
```

设计细节请参阅[架构说明](docs/MVP_ARCHITECTURE.md)。

Windows 上使用 Python 3.11 且项目路径含中文等非 ASCII 字符时，如果 Python 启动时报 `.pth` 文件 `UnicodeDecodeError`，可改用非 editable 安装。之后在工具命令中加 `--no-sync`，避免 uv 重新生成 editable 安装：

```bash
uv sync --locked --dev --no-editable
uv run --no-sync pytest --cov=rulecraft --cov-fail-under=85
```

## 许可证

MIT，详见 [LICENSE](LICENSE)。
