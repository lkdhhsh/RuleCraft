"""Copy, symlink, and atomic materialization strategies."""

from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path

from rulecraft.core.models import DesiredArtifact, SyncMode
from rulecraft.exceptions import SyncError


class SyncStrategy:
    """Materialize planned artifacts with file-level atomic replacement."""

    def materialize(self, artifact: DesiredArtifact, destination: Path, mode: SyncMode) -> SyncMode:
        """Write one artifact and return the effective materialization mode."""
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise SyncError(
                f"Cannot create destination directory for {destination}: {exc}"
            ) from exc
        if artifact.kind == "rendered":
            if artifact.content is None:
                raise SyncError(f"Rendered artifact has no content: {artifact.dest_path}")
            self._replace_with_file(destination, artifact.content)
            return "copy"

        if artifact.source_path is None:
            raise SyncError(f"Mirrored artifact has no source: {artifact.dest_path}")
        source = artifact.source_path
        if not source.exists():
            raise SyncError(f"Artifact source no longer exists: {source}")

        if mode in ("auto", "symlink"):
            try:
                self._replace_with_symlink(destination, source)
                return "symlink"
            except OSError as exc:
                if mode == "symlink":
                    raise SyncError(f"Cannot create symlink at {destination}: {exc}") from exc

        try:
            self._replace_with_copy(destination, source)
            return "copy"
        except OSError as exc:
            raise SyncError(f"Cannot copy {source} to {destination}: {exc}") from exc

    def remove(self, destination: Path) -> None:
        """Remove a managed file, directory, or symlink."""
        try:
            if destination.is_symlink() or destination.is_file():
                destination.unlink(missing_ok=True)
            elif destination.is_dir():
                shutil.rmtree(destination)
        except OSError as exc:
            raise SyncError(f"Cannot remove managed artifact at {destination}: {exc}") from exc

    def _replace_with_file(self, destination: Path, content: bytes) -> None:
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=destination.parent,
                prefix=f".{destination.name}-",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(content)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            self._replace_path(destination, temporary_path)
        except OSError as exc:
            if temporary_path is not None:
                self._remove_staging_path(temporary_path)
            raise SyncError(f"Cannot write rendered artifact at {destination}: {exc}") from exc

    def _replace_with_symlink(self, destination: Path, source: Path) -> None:
        temporary_path = destination.parent / f".{destination.name}-{uuid.uuid4().hex}.link"
        os.symlink(source.resolve(), temporary_path, target_is_directory=source.is_dir())
        self._replace_path(destination, temporary_path)

    def _replace_with_copy(self, destination: Path, source: Path) -> None:
        temporary_path = destination.parent / f".{destination.name}-{uuid.uuid4().hex}.tmp"
        try:
            if source.is_dir():
                shutil.copytree(source, temporary_path)
            else:
                shutil.copy2(source, temporary_path)
        except OSError:
            self._remove_staging_path(temporary_path)
            raise
        self._replace_path(destination, temporary_path)

    def _replace_path(self, destination: Path, staged: Path) -> None:
        backup_path = destination.parent / f".{destination.name}-{uuid.uuid4().hex}.bak"
        had_destination = destination.exists() or destination.is_symlink()
        try:
            if had_destination:
                os.replace(destination, backup_path)
            os.replace(staged, destination)
        except OSError:
            try:
                if had_destination and (backup_path.exists() or backup_path.is_symlink()):
                    os.replace(backup_path, destination)
            finally:
                self._remove_staging_path(staged)
            raise
        if had_destination:
            self._remove_staging_path(backup_path)

    @staticmethod
    def _remove_staging_path(path: Path) -> None:
        if path.is_symlink() or path.is_file():
            path.unlink(missing_ok=True)
        elif path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
