"""Codex rules and skill adapter."""

from __future__ import annotations

from rulecraft.adapters.base import (
    ToolAdapter,
    applicable_rules,
    rendered_artifact,
    skills_for_target,
)
from rulecraft.adapters.claude import _aggregate_rules
from rulecraft.core.models import DesiredArtifact, TargetConfig, WorkspaceIR


class CodexAdapter:
    name = "codex"

    def plan_artifacts(self, ir: WorkspaceIR, target_cfg: TargetConfig) -> list[DesiredArtifact]:
        if not target_cfg.enabled:
            return []
        content, diagnostics = _aggregate_rules(applicable_rules(ir, self.name), "AGENTS.md")
        artifacts = [rendered_artifact("AGENTS.md", self.name, content, diagnostics)]
        artifacts.extend(skills_for_target(ir, self.name))
        return artifacts


def adapter() -> ToolAdapter:
    return CodexAdapter()
