"""Adapter protocol and artifact constructors."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Protocol

from rulecraft.core.models import (
    DesiredArtifact,
    Diagnostic,
    RuleDoc,
    TargetConfig,
    WorkspaceIR,
)
from rulecraft.fs.hashing import hash_path


class ToolAdapter(Protocol):
    """Convert the shared workspace IR into target-specific artifacts."""

    name: str

    def plan_artifacts(self, ir: WorkspaceIR, target_cfg: TargetConfig) -> list[DesiredArtifact]:
        """Return artifacts without writing to disk."""


def rendered_artifact(
    destination: str,
    owner: str,
    content: str | bytes,
    diagnostics: tuple[Diagnostic, ...] = (),
) -> DesiredArtifact:
    """Create a generated-file artifact with its content hash."""
    encoded = content.encode("utf-8") if isinstance(content, str) else content
    return DesiredArtifact(
        dest_path=Path(destination),
        owners=(owner,),
        kind="rendered",
        content=encoded,
        expected_hash=hashlib.sha256(encoded).hexdigest(),
        diagnostics=diagnostics,
    )


def mirror_artifact(destination: str, owner: str, source: Path) -> DesiredArtifact:
    """Create a file or directory mirror artifact."""
    kind = "mirror_dir" if source.is_dir() else "mirror_file"
    expected_hash = hash_path(source)
    if expected_hash is None:
        raise FileNotFoundError(source)
    return DesiredArtifact(
        dest_path=Path(destination),
        owners=(owner,),
        kind=kind,
        source_path=source,
        expected_hash=expected_hash,
    )


def applicable_rules(ir: WorkspaceIR, adapter_name: str) -> tuple[RuleDoc, ...]:
    """Return rules that explicitly target this adapter, in stable priority order."""
    return tuple(
        sorted(
            (rule for rule in ir.rules if adapter_name in rule.targets),
            key=lambda rule: (-rule.priority, rule.id.casefold()),
        )
    )


def skills_for_target(ir: WorkspaceIR, adapter_name: str) -> list[DesiredArtifact]:
    """Mirror all workspace skills into the target's skill directory."""
    return [
        mirror_artifact(f"{_skill_root(adapter_name)}/{skill.name}", adapter_name, skill.source_dir)
        for skill in ir.skills
    ]


def _skill_root(adapter_name: str) -> str:
    if adapter_name == "cursor":
        return ".cursor/skills"
    if adapter_name == "claude":
        return ".claude/skills"
    return ".agents/skills"
