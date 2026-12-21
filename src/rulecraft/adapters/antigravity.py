"""Antigravity rules and shared skill adapter."""

from __future__ import annotations

import yaml

from rulecraft.adapters.base import (
    ToolAdapter,
    applicable_rules,
    rendered_artifact,
    skills_for_target,
)
from rulecraft.core.models import DesiredArtifact, Diagnostic, RuleDoc, TargetConfig, WorkspaceIR
from rulecraft.exceptions import ConfigLoadError

MAX_RULE_BYTES = 24 * 1024


class AntigravityAdapter:
    name = "antigravity"

    def plan_artifacts(self, ir: WorkspaceIR, target_cfg: TargetConfig) -> list[DesiredArtifact]:
        if not target_cfg.enabled:
            return []
        strategy = target_cfg.rule_strategy or "rules_dir"
        rules = applicable_rules(ir, self.name)
        artifacts: list[DesiredArtifact] = []
        if strategy == "gemini_md":
            content, aggregate_diagnostics = _render_aggregate(rules)
            artifacts.append(
                rendered_artifact("GEMINI.md", self.name, content, aggregate_diagnostics)
            )
        elif strategy == "rules_dir":
            for rule in rules:
                trigger = "always_on" if rule.always_apply else "model_decision"
                frontmatter: dict[str, object] = {
                    "description": rule.description or rule.title,
                    "trigger": trigger,
                }
                if rule.globs:
                    frontmatter["globs"] = list(rule.globs)
                metadata = yaml.safe_dump(
                    frontmatter,
                    allow_unicode=True,
                    default_flow_style=False,
                    sort_keys=False,
                )
                content = f"---\n{metadata}---\n\n# {rule.title}\n\n{rule.body}"
                rule_diagnostics: tuple[Diagnostic, ...] = ()
                if len(content.encode("utf-8")) > MAX_RULE_BYTES:
                    rule_diagnostics = (
                        Diagnostic(
                            level="ERROR",
                            code="ANTIGRAVITY_RULE_TOO_LARGE",
                            message=(
                                f"Rule {rule.id!r} uses {len(content.encode('utf-8'))} bytes, "
                                f"exceeding the {MAX_RULE_BYTES}-byte limit."
                            ),
                            path=rule.source_path,
                        ),
                    )
                artifacts.append(
                    rendered_artifact(
                        f".agents/rules/{rule.id}.md", self.name, content, rule_diagnostics
                    )
                )
        else:
            raise ConfigLoadError(f"Unsupported Antigravity rule_strategy {strategy!r}")
        artifacts.extend(skills_for_target(ir, self.name))
        return artifacts


def _render_aggregate(rules: tuple[RuleDoc, ...]) -> tuple[str, tuple[Diagnostic, ...]]:
    from rulecraft.adapters.claude import _aggregate_rules

    return _aggregate_rules(rules, "GEMINI.md")


def adapter() -> ToolAdapter:
    return AntigravityAdapter()
