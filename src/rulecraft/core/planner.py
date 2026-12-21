"""Pure planning for artifact creation, updates, conflicts, and pruning."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from rulecraft.adapters.base import ToolAdapter
from rulecraft.core.manifest import ManifestStore, destination_is_within_root
from rulecraft.core.models import (
    ActionType,
    DesiredArtifact,
    Diagnostic,
    ManifestEntry,
    PlannedAction,
    SyncMode,
    TargetConfig,
    WorkspaceIR,
)
from rulecraft.exceptions import SyncError
from rulecraft.fs.hashing import hash_path

_WINDOWS_DRIVE = re.compile(r"^[a-zA-Z]:")


@dataclass(frozen=True)
class SyncPlan:
    """Immutable inputs and planned actions for one sync invocation."""

    root: Path
    mode: SyncMode
    prune: bool
    force: bool
    actions: tuple[PlannedAction, ...]
    manifest: dict[Path, ManifestEntry]


class Planner:
    """Build plans without mutating the project filesystem."""

    def plan(
        self,
        workspace: WorkspaceIR,
        adapters: tuple[ToolAdapter, ...],
        *,
        targets: tuple[str, ...] | None = None,
        mode: SyncMode | None = None,
        force: bool = False,
        prune: bool | None = None,
    ) -> SyncPlan:
        root = workspace.root.resolve()
        effective_mode = mode or workspace.config.sync.mode
        effective_prune = workspace.config.sync.prune if prune is None else prune
        manifest = ManifestStore(root).read()
        manifest_by_key = {_path_key(path): (path, entry) for path, entry in manifest.items()}

        configured_targets = workspace.config.targets
        selected_names = set(targets) if targets else None
        known_names = {adapter.name for adapter in adapters}
        if selected_names:
            unknown = selected_names - known_names
            if unknown:
                raise SyncError(f"Unknown target(s): {', '.join(sorted(unknown))}")

        candidates: dict[str, DesiredArtifact] = {}
        conflicts: dict[str, PlannedAction] = {}
        for adapter in adapters:
            target_cfg = configured_targets.get(adapter.name, TargetConfig(enabled=False))
            if not target_cfg.enabled:
                continue
            for artifact in adapter.plan_artifacts(workspace, target_cfg):
                destination = _normalize_destination(artifact.dest_path)
                if destination is None or not destination_is_within_root(root, destination):
                    conflicts[_path_key(artifact.dest_path)] = PlannedAction(
                        action_type="CONFLICT",
                        dest_path=artifact.dest_path,
                        reason=(
                            "Artifact destination must be project-relative and resolve within "
                            "the project root."
                        ),
                        artifact=artifact,
                        diagnostics=artifact.diagnostics,
                    )
                    continue
                key = _path_key(destination)
                normalized_artifact = artifact.model_copy(update={"dest_path": destination})
                previous = candidates.get(key)
                if previous is None:
                    candidates[key] = normalized_artifact
                elif (
                    previous.expected_hash == normalized_artifact.expected_hash
                    and previous.kind == normalized_artifact.kind
                ):
                    owners = tuple(sorted(set(previous.owners + normalized_artifact.owners)))
                    diagnostics = tuple(
                        dict.fromkeys(previous.diagnostics + normalized_artifact.diagnostics)
                    )
                    candidates[key] = previous.model_copy(
                        update={"owners": owners, "diagnostics": diagnostics}
                    )
                else:
                    conflicts[key] = PlannedAction(
                        action_type="CONFLICT",
                        dest_path=destination,
                        reason="Enabled targets produced different artifacts for the same path.",
                        artifact=normalized_artifact,
                        diagnostics=(
                            Diagnostic(
                                level="ERROR",
                                code="SHARED_DESTINATION_CONFLICT",
                                message="Targets must agree on the content of shared output paths.",
                                path=destination,
                            ),
                        ),
                    )

        actions: list[PlannedAction] = [
            action
            for action in conflicts.values()
            if selected_names is None
            or action.artifact is None
            or selected_names.intersection(action.artifact.owners)
        ]
        for key, artifact in candidates.items():
            if selected_names is not None and not selected_names.intersection(artifact.owners):
                continue
            if key in conflicts:
                continue
            if any(item.level == "ERROR" for item in artifact.diagnostics):
                actions.append(
                    PlannedAction(
                        action_type="CONFLICT",
                        dest_path=artifact.dest_path,
                        reason="Adapter reported an artifact error.",
                        artifact=artifact,
                        diagnostics=artifact.diagnostics,
                    )
                )
                continue
            previous_item = manifest_by_key.get(key)
            previous_hash = previous_item[1].artifact_hash if previous_item else None
            actual_hash = _actual_hash(root / artifact.dest_path, root)
            action_type, reason = _desired_action(
                previous_hash, actual_hash, artifact.expected_hash, force
            )
            actions.append(
                PlannedAction(
                    action_type=action_type,
                    dest_path=artifact.dest_path,
                    reason=reason,
                    artifact=artifact,
                    diagnostics=artifact.diagnostics,
                )
            )

        desired_keys = set(candidates) | set(conflicts)
        if effective_prune:
            for key, (destination, entry) in manifest_by_key.items():
                if selected_names is not None and not selected_names.intersection(entry.owners):
                    continue
                if key in desired_keys:
                    continue
                actual_hash = _actual_hash(root / destination, root)
                if actual_hash is None or actual_hash == entry.artifact_hash:
                    actions.append(
                        PlannedAction(
                            action_type="DELETE",
                            dest_path=destination,
                            reason=(
                                "Remove orphaned artifact."
                                if actual_hash is not None
                                else "Remove stale manifest entry for a missing artifact."
                            ),
                        )
                    )
                else:
                    actions.append(
                        PlannedAction(
                            action_type="CONFLICT",
                            dest_path=destination,
                            reason="Orphaned artifact was modified after the last sync.",
                            diagnostics=(
                                Diagnostic(
                                    level="WARNING",
                                    code="MODIFIED_ORPHAN",
                                    message="The modified artifact was kept and was not pruned.",
                                    path=destination,
                                ),
                            ),
                        )
                    )

        actions.sort(key=lambda item: (_path_key(item.dest_path), item.action_type))
        return SyncPlan(
            root=root,
            mode=effective_mode,
            prune=effective_prune,
            force=force,
            actions=tuple(actions),
            manifest=manifest,
        )


def _desired_action(
    manifest_hash: str | None,
    actual_hash: str | None,
    expected_hash: str,
    force: bool,
) -> tuple[ActionType, str]:
    if actual_hash == expected_hash:
        return "SKIP", "Artifact already matches the expected content."
    if manifest_hash is None:
        if actual_hash is None:
            return "CREATE", "Artifact does not exist."
        if force:
            return "UPDATE", "Force replaces an unmanaged artifact."
        return "CONFLICT", "Artifact exists but is not tracked by the manifest."
    if actual_hash == manifest_hash:
        return "UPDATE", "Source artifact changed since the previous sync."
    if force:
        return "UPDATE", "Force replaces a modified or missing artifact."
    if expected_hash == manifest_hash:
        return "CONFLICT", "Destination drifted or was deleted after the previous sync."
    return "CONFLICT", "Source and destination both changed since the previous sync."


def _normalize_destination(path: Path) -> Path | None:
    raw = path.as_posix().replace("\\", "/")
    pure = PurePosixPath(raw)
    if pure.is_absolute() or _WINDOWS_DRIVE.match(raw) or ".." in pure.parts:
        return None
    normalized = Path(*[part for part in pure.parts if part not in ("", ".")])
    return normalized if normalized.parts else None


def _path_key(path: Path) -> str:
    return path.as_posix().casefold()


def _actual_hash(path: Path, root: Path) -> str | None:
    try:
        return hash_path(path, allowed_root=root)
    except OSError as exc:
        raise SyncError(f"Cannot inspect destination {path}: {exc}") from exc
