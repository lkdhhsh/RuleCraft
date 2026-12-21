"""Typed intermediate representation for RuleCraft projects."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DEFAULT_TARGETS = ("cursor", "claude", "codex", "antigravity")
SyncMode = Literal["auto", "copy", "symlink"]
DiagnosticLevel = Literal["ERROR", "WARNING", "INFO"]
ArtifactKind = Literal["rendered", "mirror_file", "mirror_dir"]
ActionType = Literal["CREATE", "UPDATE", "SKIP", "CONFLICT", "DELETE"]


class StrictModel(BaseModel):
    """Base model that is immutable and rejects unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ProjectSettings(StrictModel):
    name: str | None = None
    source_dir: str = ".ai"


class SyncSettings(StrictModel):
    mode: SyncMode = "symlink"
    prune: bool = True


class TargetConfig(StrictModel):
    enabled: bool = True
    rule_strategy: str | None = None


class LintSettings(StrictModel):
    max_always_on_tokens: int = Field(default=2500, gt=0)


class RuleCraftConfig(StrictModel):
    schema_version: Literal["1"] = "1"
    project: ProjectSettings = Field(default_factory=ProjectSettings)
    sync: SyncSettings = Field(default_factory=SyncSettings)
    targets: dict[str, TargetConfig] = Field(default_factory=dict)
    lint: LintSettings = Field(default_factory=LintSettings)


class RuleDoc(StrictModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = ""
    always_apply: bool = False
    globs: tuple[str, ...] = ()
    priority: int = 0
    targets: tuple[str, ...] = DEFAULT_TARGETS
    body: str
    source_path: Path
    content_hash: str


class SkillDoc(StrictModel):
    name: str = Field(min_length=1)
    description: str = ""
    version: str | None = None
    source_dir: Path
    entry_file: Path
    extra_files: tuple[Path, ...] = ()
    content_hash: str


class WorkspaceIR(StrictModel):
    root: Path
    config: RuleCraftConfig
    rules: tuple[RuleDoc, ...] = ()
    skills: tuple[SkillDoc, ...] = ()


class Diagnostic(StrictModel):
    level: DiagnosticLevel
    code: str
    message: str
    path: Path | None = None


class DesiredArtifact(StrictModel):
    dest_path: Path
    owners: tuple[str, ...]
    kind: ArtifactKind
    content: bytes | None = None
    source_path: Path | None = None
    expected_hash: str
    diagnostics: tuple[Diagnostic, ...] = ()


class ManifestEntry(StrictModel):
    dest_path: Path
    owners: tuple[str, ...]
    mode: SyncMode
    source_hash: str | None = None
    artifact_hash: str
    synced_at: str


class ManifestFile(StrictModel):
    schema_version: Literal[1] = 1
    entries: tuple[ManifestEntry, ...] = ()


class PlannedAction(StrictModel):
    action_type: ActionType
    dest_path: Path
    reason: str
    artifact: DesiredArtifact | None = None
    diagnostics: tuple[Diagnostic, ...] = ()


class ImportCandidate(StrictModel):
    asset_kind: Literal["rule", "skill"]
    source_path: Path
    payload: dict[str, object]


class ImportResult(StrictModel):
    candidates: tuple[ImportCandidate, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
