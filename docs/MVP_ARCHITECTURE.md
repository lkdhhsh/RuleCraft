# RuleCraft MVP 架构设计文档

> **项目名称**：`rulecraft`  
> **技术栈**：Python 3.11+ / Typer / Rich / Pydantic v2 / uv  
> **文档状态**：Draft v0.1（MVP 设计基线）  
> **核心定位**：跨 AI 编程工具的 Rules 与 Skills 声明式统一管理器（CLI）

---

## 1. 背景与设计目标

### 1.1 问题背景
现代开发者经常在同一个代码仓库中混用多个 AI 编程工具（如 Cursor、Claude Code、Codex、Antigravity 等），但不同工具对配置目录与文件格式的要求各不相同：

| 工具 | 常驻规则（Rules）位置与格式 | 按需技能（Skills）位置与格式 |
| :--- | :--- | :--- |
| **Cursor** | `.cursor/rules/*.mdc`（含 `globs`/`alwaysApply` Frontmatter） | `.cursor/skills/<name>/SKILL.md` |
| **Claude Code** | `CLAUDE.md`（单文件聚合或 `@import`） | `.claude/skills/<name>/SKILL.md` |
| **Codex / 通用标准** | `AGENTS.md`（Linux Foundation 规范） | `.agents/skills/<name>/SKILL.md` |
| **Antigravity** | `.agents/rules/*.md`（支持 `trigger` 渐进式披露）或 `GEMINI.md` | `.agents/skills/<name>/SKILL.md` |

这导致了三个典型痛点：
1. **配置漂移（Drift）**：改了 Cursor 规则却忘了更新 `CLAUDE.md`，团队成员拿到的 AI 上下文不一致。
2. **手工维护成本高**：同一条架构规范或工作流技能需要在多个目录重复拷贝。
3. **误覆盖风险**：简单粗暴的同步脚本容易覆盖开发者在目标工具目录里临时手改的内容。

### 1.2 核心设计目标
1. **SSOT（单一事实来源）**：仓库内仅维护一份标准化的 `.ai/` 目录与 `rulecraft.toml`，所有目标工具配置均由其确定性生成或链接。
2. **幂等与防覆盖**：基于 SHA-256 内容哈希的三态比对机制，精准识别“上游变更”“下游手改”与“双向冲突”，拒绝静默覆盖。
3. **适配器解耦**：核心调度引擎与具体工具格式分离；新增内置目标只需实现 `ToolAdapter` 接口，第三方扩展作为后续能力。
4. **跨平台健壮性**：原生兼容 Linux / macOS / Windows，针对 Windows 符号链接权限受限场景提供自动降级策略。

### 1.3 MVP 范围界定

| 范围 | 内容 |
| :--- | :--- |
| **In Scope（MVP 必做）** | `.ai/` SSOT 规范与 `rulecraft.toml` 解析；4 个内置 Adapter（Cursor / Claude / Codex / Antigravity）；`init` / `sync` / `status` / `diff` / `lint` 核心命令；三态哈希 Manifest 防冲突机制；Copy/Symlink 策略与 Windows 降级；单元测试 + 端到端测试 + 三端 CI。 |
| **Out of Scope（后续迭代）** | 第三方 Adapter 的 `entry_points` 自动发现；远程 GitHub Skill 包拉取与 `rulecraft.lock` 锁文件；MCP JSON 配置脱敏同步；`watch` 文件监听热同步；`pre-commit` Hook 官方仓库封装。 |

---

## 2. 核心概念与目录规范

### 2.1 SSOT 标准目录结构
在目标代码仓库的根目录中，`rulecraft` 约定的规范结构如下：

```text
<project-root>/
├── rulecraft.toml                # 主配置文件（声明启用的目标工具、同步模式、全局选项）
├── .ai/                          # SSOT 资产根目录（纳入 Git 版本控制）
│   ├── rules/                    # 常驻规则目录（支持嵌套分类）
│   │   ├── coding-style.md
│   │   └── python-backend.md
│   ├── skills/                   # 按需技能目录（每个子目录为一个独立 Skill）
│   │   └── code-review/
│   │       ├── SKILL.md          # 必需：技能主文档（含 YAML Frontmatter）
│   │       └── scripts/          # 可选：附属脚本/模板资源
│   └── ...
├── .rulecraft/
│   └── manifest.json             # 本地同步状态记录（默认加入 .gitignore）
├── CLAUDE.md                     # 由 ClaudeAdapter 生成
├── AGENTS.md                     # 由 CodexAdapter 生成
├── .cursor/rules/*.mdc           # 由 CursorAdapter 生成
└── .agents/
    ├── rules/*.md                # 由 AntigravityAdapter 生成
    └── skills/<name>/SKILL.md    # 由 AntigravityAdapter / CodexAdapter 共享生成（Planner 自动去重）
```

### 2.2 `rulecraft.toml` 配置示例

```toml
schema_version = "1"

[project]
name = "my-service"
source_dir = ".ai"

[sync]
# 默认同步模式：symlink（直通型资产使用符号链接，编译型文件自动 copy）| auto | copy
mode = "symlink"
# 当检测到未追踪的孤立历史生成文件时是否自动清理
prune = true

[targets.cursor]
enabled = true

[targets.claude]
enabled = true
# Claude 规则生成策略：inline（合并内容到 CLAUDE.md）| import（通过 @AGENTS.md 引入）
rule_strategy = "inline"

[targets.codex]
enabled = true

[targets.antigravity]
enabled = true
# Antigravity 规则生成策略：rules_dir（独立 .agents/rules/*.md）| gemini_md（聚合为 GEMINI.md）
rule_strategy = "rules_dir"

[lint]
# 常驻 Rules 总 Token 预算告警阈值（近似估算）
max_always_on_tokens = 2500
```

### 2.3 资产文件标准格式

#### Rule 文件（`.ai/rules/*.md`）
使用 YAML Frontmatter 声明元数据，正文为标准 Markdown：

```markdown
---
id: python-backend
title: Python 后端开发规范
description: 适用于所有 Python 源码目录的编码与类型注解规范
always_apply: false
globs:
  - "src/**/*.py"
  - "tests/**/*.py"
priority: 10
targets: ["cursor", "claude", "codex", "antigravity"] # 可选，默认全部启用目标
---

# Python 后端开发规范
- 所有公共函数必须包含完整的类型注解。
- 禁止使用裸 `except:` 语句。
```

#### Skill 文件（`.ai/skills/<skill-name>/SKILL.md`）

```markdown
---
name: code-review
description: 执行提交前代码审查，检查安全性、边界条件与测试覆盖率。
version: "0.1.0"
---

# Code Review 工作流
1. 运行 `git diff --staged` 检查待提交变更...
```

---

## 3. 系统总体架构

### 3.1 分层架构图

```mermaid
flowchart TD
    User["开发者 / CI 流水线"] --> CLI["CLI 交互层 (Typer + Rich)"]
    CLI --> Engine["核心调度引擎 (SyncEngine)"]
    CLI --> Linter["规则体检器 (RuleLinter)"]

    subgraph Core["核心层 (src/rulecraft/core)"]
        Engine --> Loader["资产加载器 (Config & IR Loader)"]
        Engine --> Manifest["状态与漂移检测器 (ManifestStore)"]
        Loader --> Models["Pydantic v2 中间表示 (IR Models)"]
        Linter --> Models
    end

    subgraph Adapters["适配器层 (src/rulecraft/adapters)"]
        Engine --> Registry["适配器注册表 (AdapterRegistry)"]
        Registry --> A1["CursorAdapter"]
        Registry --> A2["ClaudeAdapter"]
        Registry --> A3["CodexAdapter"]
        Registry --> A4["AntigravityAdapter"]
    end

    subgraph FS["文件系统策略层 (src/rulecraft/fs)"]
        Engine --> Strategy["SyncStrategy (Copy / Symlink / AutoFallback)"]
    end

    Strategy --> Disk["本地仓库文件系统"]
```

### 3.2 代码包结构设计

```text
rulecraft/
├── pyproject.toml                  # uv + hatchling 构建与依赖配置
├── README.md                       # 项目说明与 GIF 演示
├── docs/
│   └── MVP_ARCHITECTURE.md         # 本文档
├── src/
│   └── rulecraft/
│       ├── __init__.py
│       ├── cli.py                  # Typer 主入口与子命令注册
│       ├── exceptions.py           # 分层自定义异常体系
│       ├── core/
│       │   ├── models.py           # Pydantic v2 IR 模型（RuleDoc, SkillDoc, Config 等）
│       │   ├── loader.py           # 读取 rulecraft.toml 与 .ai/ 资产并转为 IR
│       │   ├── manifest.py         # SHA-256 哈希计算、Manifest 读写与三态冲突检测
│       │   ├── planner.py          # 生成变更计划（PlannedAction 列表）
│       │   ├── engine.py           # 执行计划、支持 dry-run 与单文件原子写入
│       │   └── linter.py           # Frontmatter 校验、glob 检查、Token 估算
│       ├── adapters/
│       │   ├── base.py             # ToolAdapter 协议/抽象基类 + OutputArtifact
│       │   ├── registry.py         # 内置适配器注册（预留第三方扩展接口）
│       │   ├── cursor.py           # Cursor (.cursor/rules/*.mdc + .cursor/skills/)
│       │   ├── claude.py           # Claude Code (CLAUDE.md + .claude/skills/)
│       │   ├── codex.py            # Codex / AGENTS.md + .agents/skills/
│       │   └── antigravity.py      # Antigravity (.agents/rules/*.md 或 GEMINI.md + .agents/skills/)
│       ├── fs/
│       │   ├── strategy.py         # CopyStrategy / SymlinkStrategy / Windows 降级探测
│       │   └── diff.py             # 统一 Unified Diff 生成与 Rich 渲染
│       └── templates/              # Jinja2 渲染模板（CLAUDE.md / AGENTS.md / .mdc）
├── tests/
│   ├── conftest.py                 # 通用 tmp_path 项目夹具
│   ├── unit/                       # 模型、Manifest 冲突矩阵、Linter、Adapter 单元测试
│   └── integration/                # CliRunner 端到端测试（init/sync/status/diff/lint）
└── .github/
    └── workflows/
        └── ci.yml                  # Ruff + Mypy + 三端（Ubuntu/macOS/Windows）Pytest
```

---

## 4. 核心数据模型（IR 中间表示）

所有外部文件解析后均转化为强类型、不可变（`frozen=True`）的 Pydantic v2 模型，确保核心引擎与具体文件格式解耦：

| 模型名称 | 核心字段 | 说明 |
| :--- | :--- | :--- |
| `RuleDoc` | `id`, `title`, `description`, `always_apply`, `globs`, `priority`, `targets`, `body`, `source_path`, `content_hash` | 单条常驻规则的标准化中间表示 |
| `SkillDoc` | `name`, `description`, `version`, `source_dir`, `entry_file`, `extra_files`, `content_hash` | 单个按需技能包（含附属文件列表） |
| `WorkspaceIR` | `config`, `rules: list[RuleDoc]`, `skills: list[SkillDoc]` | 整个仓库的完整内存快照 |
| `DesiredArtifact` | `dest_path`, `owners`, `kind` (`rendered` \| `mirror_file` \| `mirror_dir`), `content` 或 `source_path`, `expected_hash`, `diagnostics` | Adapter 计算出的期望输出产物；`owners` 是声明该路径的目标集合 |
| `ManifestEntry` | `dest_path`, `owners`, `mode`, `source_hash`, `artifact_hash`, `synced_at` | 上一次成功同步时的状态快照；`owners` 为当前共享该路径的启用目标 |
| `PlannedAction` | `action_type` (`CREATE` \| `UPDATE` \| `SKIP` \| `CONFLICT` \| `DELETE`), `dest_path`, `reason`, `artifact`, `diagnostics` | Planner 产出的单步执行计划，供 `--dry-run` 与 `engine` 消费 |
| `ImportCandidate` / `ImportResult` | 候选资产、来源路径、诊断；候选列表与汇总诊断 | 当前 `init --import` 预检候选并直接写入 `.ai/`，不逐条确认 |

---

## 5. 关键机制设计

### 5.1 适配器协议与注册扩展

每个目标工具实现统一的 `ToolAdapter` 抽象接口。生成能力是必需的，导入接口保持一致，具体格式支持可逐步补齐：

```python
class ToolAdapter(Protocol):
    name: str  # 如 "cursor" / "claude"

    def detect_existing(self, root: Path) -> list[Path]:
        """探测仓库中已有的该工具原生配置文件（供 init 导入使用）"""
        ...

    def plan_artifacts(self, ir: WorkspaceIR, target_cfg: TargetConfig) -> list[DesiredArtifact]:
        """将统一 IR 转换为该工具期望的目标产物列表（纯函数，无磁盘副作用）"""
        ...

    def import_existing(self, root: Path) -> ImportResult:
        """将已有原生配置解析为待确认导入的候选资产和诊断"""
        ...
```

- **纯函数规划**：`plan_artifacts` 只做内存计算不写磁盘，因此极易进行单元测试，且天然支持 `--dry-run` 和 `diff`。
- **适配器注册机制**：MVP 中 `AdapterRegistry` 显式注册 4 个内置适配器。注册接口保持稳定，第三方 `entry_points` 自动发现留待后续版本实现。

`ImportCandidate` 包含识别到的资产与来源路径，`ImportResult` 汇总候选和诊断。当前 `init --import` 会预检已有 `CLAUDE.md`、`AGENTS.md` 和 Cursor `.mdc` 文件，再自动写入可识别内容。导入前会校验路径和 Cursor frontmatter，已有导入目标会跳过，不覆盖已有文件。CLI 报告导入数量，不提供逐条交互确认。

#### 内置适配器映射规范

| Adapter | Rules 产物形态 | Skills 产物形态 | 备注 |
| :--- | :--- | :--- | :--- |
| `cursor` | 每条 Rule 渲染为独立 `.cursor/rules/<id>.mdc`（带 YAML frontmatter） | `.cursor/skills/<name>/` 镜像或软链 | 支持 `globs` 与 `alwaysApply` 精准映射 |
| `claude` | 按 `priority` 排序合并渲染为根目录 `CLAUDE.md`（附自动生成头注释） | `.claude/skills/<name>/` 镜像或软链 | 支持 `rule_strategy = "import"` 生成 `@AGENTS.md` |
| `codex` | 按 `priority` 排序合并渲染为根目录 `AGENTS.md` | `.agents/skills/<name>/` 镜像或软链 | 遵循社区通用 `AGENTS.md` 规范 |
| `antigravity` | 默认每条 Rule 渲染为 `.agents/rules/<id>.md`（映射 `trigger: always_on` / `model_decision`）；可选聚合为 `GEMINI.md` | `.agents/skills/<name>/` 镜像或软链 | 单文件体积不超过 24 KB 限制；与 `codex` 共享 `.agents/skills/` 时由 `Planner` 自动按目标路径去重合并 |

Rule `id` 与 Skill `name` 用于生成目标路径，必须是单个路径段，不包含路径分隔符。Planner 统一目标路径后再进行共享产物合并和 Manifest 比对。

#### 字段映射与语义保留

适配器应尽量保留 `always_apply`、`globs`、`priority` 等字段的原有含义。Cursor 规则按条目输出并映射可表达的条件字段。对聚合型目标，规则仍按优先级排序，但每段需保留来源 ID、条件说明和正文。若目标格式无法表达某个条件，Adapter 在计划中产生 `WARNING` 诊断，并在生成内容中保留该条件说明；不得静默把条件规则改成无条件规则。用户可通过适配器配置选择跳过这类规则，或接受带说明的近似映射。`diff` 与 `dry-run` 应展示这些诊断。

Antigravity 的单文件大小限制在计划阶段检查。超限时产生 `ERROR`，该文件不写入，其他独立产物仍可继续同步；`lint` 和 `dry-run` 均报告文件路径与实际大小。

---

### 5.2 三态哈希比对与防覆盖机制（Drift Detection）

这是 `rulecraft` 区别于简单拷贝脚本的核心机制。每次成功 `sync` 后，在 `.rulecraft/manifest.json` 中记录每个最终产物路径上次成功生成的内容哈希。文件产物按字节计算 SHA-256，目录产物按排序后的相对路径与文件内容计算稳定的树哈希。Manifest 同时记录来源哈希、目标、同步模式和共享该产物的启用适配器，便于状态展示；冲突判断使用上次产物哈希。

再次执行 `status` / `diff` / `sync` 时，对每个最终产物路径比对三个哈希值：
- **`M`（Manifest Hash）**：上次同步时记录的产物哈希（不存在则为 `None`）
- **`E`（Expected Hash）**：本次根据最新 `.ai/` 计算出的期望产物哈希
- **`A`（Actual Hash）**：当前磁盘上目标文件的实际哈希（文件不存在则为 `None`）

#### 状态决策矩阵

| 场景 | 条件 | 判定状态 | 默认 `sync` 行为 |
| :--- | :--- | :--- | :--- |
| 1. 首次生成 | `M is None` 且 `A is None` | `CREATE` | 写入文件并记录 Manifest |
| 2. 已与期望内容一致 | `A == E`（不论 `M` 是否存在） | `SKIP (UP_TO_DATE)` | 不改文件；将 Manifest 记录为 `E`，完成首次纳管或刷新基线 |
| 3. 目标已存在且未纳管 | `M is None`、`A is not None` 且 `A != E` | `CONFLICT (UNMANAGED)` | 提示导入或使用 `--force`，默认不覆盖 |
| 4. 上游更新 | `M is not None`、`A == M` 且 `E != M` | `UPDATE` | 更新文件并记录新的产物哈希 |
| 5. 下游漂移或删除 | `M is not None`、`A != M` 且 `E == M` | `CONFLICT (DRIFTED)` | 展示 Diff；目标被删除时展示为删除冲突 |
| 6. 双向同时修改 | `M is not None`、`A != M`、`E != M` 且 `A != E` | `CONFLICT (BOTH_MODIFIED)` | 展示 Diff，提示合并或使用 `--force` |
| 7. 孤立产物 | Manifest 中有记录，但启用目标不再需要该路径 | `DELETE` 或 `CONFLICT` | `prune=true` 且 `A == M` 时删除；被修改时保留并报告冲突；`A` 已不存在时仅清除 Manifest 记录 |

矩阵按路径逐一判定，`A == E` 优先级最高，因此部分文件已更新后再次运行也能安全完成纳管。`--force` 对当前计划中的冲突产物采用 `E` 覆盖 `A`，并刷新 Manifest；它不改变 `prune` 的删除规则。`--dry-run` 展示每个产物的判定、诊断和预计操作。

多个适配器可声明同一个目标路径。Planner 按规范化后的目标路径合并产物，内容与模式一致时共享一条计划及 Manifest 记录；内容不一致时报告路径冲突，不执行该路径写入。删除判断基于所有已启用适配器产物的并集，只有没有适配器继续声明的路径才会进入 prune 流程。

---
### 5.3 跨平台同步策略与 Windows 降级

对于**编译型产物**（如合并生成的 `CLAUDE.md`、转换格式的 `.mdc`），统一采用单文件原子写入（先写临时文件再 `os.replace`，避免文件写到一半时留下不完整内容）。

一次同步涉及多个文件时不承诺跨文件系统事务。执行前先生成完整计划，随后逐个原子写入，最后原子更新 Manifest。若中途失败，Manifest 保持上次成功状态；再次执行时按实际文件重新规划，已等于 `E` 的产物会直接纳管，其余产物继续更新或报告冲突。这样无需额外维护事务日志或备份目录。

对于**直通型资产**（如 `skills/<name>/` 下的 `SKILL.md` 及附属脚本），通过 `SyncStrategy` 抽象支持两种模式：
1. **`symlink` 模式**：在目标路径创建指向 `.ai/skills/<name>` 的符号链接。
2. **`copy` 模式**：复制文件内容，并由 `ManifestStore` 纳入三态哈希追踪。
3. **`auto` 模式（可选）**：
   - 可在启动时进行轻量能力探测，用于提示预计采用的策略；
   - 实际创建链接时以目标目录的操作结果为准；
   - `auto` 模式下创建失败时清理本次未完成的链接，改用 `copy`，并在终端提示降级。若复制也失败，则报告具体路径和错误，不更新该产物的 Manifest 记录。

---

### 5.4 规则体检器（`lint`）

MVP 阶段提供 4 项高价值静态检查，输出结构化诊断（`ERROR` / `WARNING`）：
1. **Schema 校验**：使用 Pydantic 校验 `rulecraft.toml`、Rule Frontmatter 与 `SKILL.md` 的必填字段与类型。
2. **唯一性校验**：检测不同文件中是否存在重复的 Rule `id` 或 Skill `name`。
3. **Glob 有效性校验**：将 `globs` 按相对项目根目录的路径模式检查，统一使用 `/` 作为配置分隔符。默认忽略 `.git/`、`.venv/`、`build/`、`dist/` 和常见缓存目录；无匹配项时告警。目标平台的适配器负责将同一模式转换为其原生格式。
4. **Token 预算警告**：使用轻量估算（或可选 `tiktoken`）统计所有 `always_apply = true` 规则的总 Token 数，超出 `max_always_on_tokens` 时发出上下文膨胀警告。

---

## 6. CLI 命令交互与退出码设计

### 6.1 命令列表

| 命令 | 核心参数 | 功能说明 |
| :--- | :--- | :--- |
| `rulecraft init` | `--import` / `--yes` | 初始化 `.ai/` 与 `rulecraft.toml`；开启 `--import` 时自动扫描并引导导入现有 `CLAUDE.md` / `.cursor/rules` |
| `rulecraft sync` | `--dry-run`, `--force`, `--target <name>`, `--mode auto\|copy\|symlink` | 执行同步；`--dry-run` 仅打印变更计划不落盘 |
| `rulecraft status` | `--json` | 以 Rich 表格展示所有目标文件的同步状态（同步/过期/漂移/冲突/未纳管） |
| `rulecraft diff` | `--target <name>` | 对存在变更或漂移的文件输出彩色 Unified Diff |
| `rulecraft lint` | `--strict` | 执行配置与规则体检；`--strict` 模式下存在 Warning 也返回非零退出码 |

### 6.2 退出码规范（便于 CI/CD 集成）
- `0`：执行成功（无错误、无冲突）。
- `1`：检测到漂移/冲突（如 `sync` 遇到未解决冲突，或 `lint` 发现规则错误）。
- `2`：配置格式错误或 CLI 参数非法。

---

## 7. 工程化与测试策略

为了满足求职展示的工程规范要求，MVP 阶段同步建立以下质量基线：

1. **包管理与分发**：
   - 使用 `uv` 管理虚拟环境与锁文件（`uv.lock`），构建后端使用 `hatchling`。
   - 在 `pyproject.toml` 配置 `[project.scripts] rulecraft = "rulecraft.cli:app"`，支持 `uvx rulecraft` 免安装体验。
2. **静态检查**：
   - `ruff check` + `ruff format` 统一代码风格；
   - `mypy --strict src/` 全量严格类型检查。
3. **测试金字塔（目标覆盖率 >= 85%）**：
   - **单元测试（`tests/unit/`）**：重点覆盖三态哈希冲突矩阵的 7 种状态、各 Adapter 的渲染输出（Snapshot 断言）、Linter 的各类边界条件。
   - **集成测试（`tests/integration/`）**：基于 `pytest` 的 `tmp_path` 与 `typer.testing.CliRunner`，模拟完整仓库生命周期（`init` -> `sync` -> 手改目标文件 -> `status`/`diff` -> `sync --force`），并 Mock Windows `OSError(1314)` 验证降级逻辑。
4. **CI 矩阵（GitHub Actions）**：
   - 在 `ubuntu-latest`、`macos-latest`、`windows-latest` × Python `3.11 / 3.12 / 3.13` 上运行全量测试与静态检查。

---

## 8. MVP 开发里程碑建议

| 阶段 | 目标 | 交付物 |
| :--- | :--- | :--- |
| **Milestone 1：项目骨架与 IR** | 搭建工程脚手架与核心数据模型 | `pyproject.toml`、CI 配置、`models.py`、`loader.py` + 单元测试 |
| **Milestone 2：核心引擎与适配器** | 跑通端到端 `sync`（支持 4 个工具） | `manifest.py`、`planner.py`、`engine.py`、`strategy.py`、4 个 Adapter |
| **Milestone 3：交互体验与体检** | 补全 `init` / `status` / `diff` / `lint` | Rich 美化输出、Unified Diff、规则体检器、集成测试 |
| **Milestone 4：开源发布与包装** | 具备开源传播与简历展示条件 | 录制终端操作 GIF、完善中英双语 README、发布 PyPI v0.1.0 |
