"""Cursor rules and skill adapter."""

from __future__ import annotations

from typing import Any

import yaml

from rulecraft.adapters.base import (
    ToolAdapter,
    applicable_rules,
    rendered_artifact,
    skills_for_target,
)
from rulecraft.core.models import DesiredArtifact, TargetConfig, WorkspaceIR


class CursorAdapter:
    name = "cursor"

    def plan_artifacts(self, ir: WorkspaceIR, target_cfg: TargetConfig) -> list[DesiredArtifact]:
        if not target_cfg.enabled:
            return []
        artifacts = []
        for rule in applicable_rules(ir, self.name):
            frontmatter: dict[str, Any] = {
                "description": rule.description,
                "alwaysApply": rule.always_apply,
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
            artifacts.append(rendered_artifact(f".cursor/rules/{rule.id}.mdc", self.name, content))
        artifacts.extend(skills_for_target(ir, self.name))
        return artifacts


def adapter() -> ToolAdapter:
    return CursorAdapter()
