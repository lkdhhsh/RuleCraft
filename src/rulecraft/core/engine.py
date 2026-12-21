"""Execute a pure sync plan and update the manifest after successful actions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from rulecraft.adapters.base import ToolAdapter
from rulecraft.core.manifest import ManifestStore
from rulecraft.core.models import (
    DesiredArtifact,
    ManifestEntry,
    PlannedAction,
    SyncMode,
    WorkspaceIR,
)
from rulecraft.core.planner import Planner, SyncPlan
from rulecraft.exceptions import ManifestError, SyncError
from rulecraft.fs.hashing import hash_path
from rulecraft.fs.strategy import SyncStrategy


@dataclass(frozen=True)
class SyncResult:
    """Actions produced by a sync, including conflicts and dry-run state."""

    actions: tuple[PlannedAction, ...]
    dry_run: bool

    @property
    def conflicts(self) -> tuple[PlannedAction, ...]:
        return tuple(action for action in self.actions if action.action_type == "CONFLICT")


class SyncEngine:
    """Plan and execute synchronization for one workspace."""

    def __init__(
        self,
        planner: Planner | None = None,
        strategy: SyncStrategy | None = None,
    ) -> None:
        self.planner = planner or Planner()
        self.strategy = strategy or SyncStrategy()

    def sync(
        self,
        workspace: WorkspaceIR,
        adapters: tuple[ToolAdapter, ...],
        *,
        targets: tuple[str, ...] | None = None,
        mode: SyncMode | None = None,
        force: bool = False,
        prune: bool | None = None,
        dry_run: bool = False,
    ) -> SyncResult:
        plan = self.planner.plan(
            workspace,
            adapters,
            targets=targets,
            mode=mode,
            force=force,
            prune=prune,
        )
        if dry_run:
            return SyncResult(actions=plan.actions, dry_run=True)
        return self._execute(plan)

    def _execute(self, plan: SyncPlan) -> SyncResult:
        store = ManifestStore(plan.root)
        entries = dict(plan.manifest)
        changed = False
        for action in plan.actions:
            if action.action_type == "CONFLICT":
                continue
            if action.action_type == "DELETE":
                self.strategy.remove(plan.root / action.dest_path)
                entries.pop(action.dest_path, None)
                changed = True
                continue
            artifact = action.artifact
            if artifact is None:
                raise SyncError(f"Planned action has no artifact: {action.dest_path}")
            destination = plan.root / action.dest_path
            effective_mode = _existing_effective_mode(artifact, destination)
            if action.action_type in ("CREATE", "UPDATE"):
                effective_mode = self.strategy.materialize(artifact, destination, plan.mode)
                changed = True
            previous = entries.get(action.dest_path)
            entry = self._manifest_entry(artifact, effective_mode, previous)
            if previous != entry:
                entries[action.dest_path] = entry
                changed = True
        if changed:
            try:
                store.write(entries)
            except (OSError, ManifestError) as exc:
                raise SyncError(
                    f"Sync completed but its manifest could not be saved: {exc}"
                ) from exc
        return SyncResult(actions=plan.actions, dry_run=False)

    @staticmethod
    def _manifest_entry(
        artifact: DesiredArtifact, mode: SyncMode, previous: ManifestEntry | None
    ) -> ManifestEntry:
        source_hash = hash_path(artifact.source_path) if artifact.source_path is not None else None
        if (
            previous is not None
            and previous.dest_path == artifact.dest_path
            and previous.owners == artifact.owners
            and previous.mode == mode
            and previous.source_hash == source_hash
            and previous.artifact_hash == artifact.expected_hash
        ):
            return previous
        return ManifestEntry(
            dest_path=artifact.dest_path,
            owners=artifact.owners,
            mode=mode,
            source_hash=source_hash,
            artifact_hash=artifact.expected_hash,
            synced_at=datetime.now(UTC).isoformat(),
        )


def _existing_effective_mode(artifact: DesiredArtifact, destination: Path) -> SyncMode:
    if artifact.kind == "rendered" or not destination.is_symlink():
        return "copy"
    return "symlink"
