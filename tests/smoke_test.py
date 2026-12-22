"""Smoke-test an installed wheel or source distribution in isolation."""

from __future__ import annotations

import os
import subprocess
import sys
import tarfile
import tempfile
from email import message_from_bytes
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile

import rulecraft


def run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    """Run the installed console script and return captured output."""
    executable = "rulecraft.exe" if os.name == "nt" else "rulecraft"
    command = Path(sys.executable).parent / executable
    if not command.is_file():
        raise RuntimeError(f"Installed RuleCraft command not found: {command}")
    return subprocess.run(
        [str(command), *arguments],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def main() -> None:
    installed_version = version("rulecraft")
    if installed_version != rulecraft.__version__:
        raise RuntimeError(
            f"Installed metadata version {installed_version} does not match package version "
            f"{rulecraft.__version__}"
        )
    if len(sys.argv) > 1:
        expected_version = os.environ.get("RULECRAFT_EXPECTED_VERSION")
        if not expected_version:
            raise RuntimeError("RULECRAFT_EXPECTED_VERSION must be set for artifact checks")
        _check_artifact(Path(sys.argv[1]), expected_version)
    with tempfile.TemporaryDirectory(prefix="rulecraft-smoke-") as directory:
        root = Path(directory)
        initialized = run_cli("init", "--root", str(root), "--yes")
        if initialized.returncode != 0:
            raise RuntimeError(initialized.stdout + initialized.stderr)
        linted = run_cli("lint", "--root", str(root))
        if linted.returncode != 0:
            raise RuntimeError(linted.stdout + linted.stderr)
        status = run_cli("status", "--root", str(root), "--json")
        if status.returncode != 0 or '"status": "CREATE"' not in status.stdout:
            raise RuntimeError(status.stdout + status.stderr)


def _check_artifact(path: Path, expected_version: str) -> None:
    if path.suffix == ".whl":
        with ZipFile(path) as archive:
            members = archive.namelist()
            metadata_path = next(name for name in members if name.endswith(".dist-info/METADATA"))
            metadata_bytes = archive.read(metadata_path)
            license_paths = [
                name for name in members if name.endswith(".dist-info/licenses/LICENSE")
            ]
            license_text = archive.read(license_paths[0]).decode("utf-8") if license_paths else ""
    else:
        with tarfile.open(path, "r:gz") as archive:
            members = archive.getmembers()
            member_names = [member.name for member in members]
            excluded_prefixes = ("/.github/", "/docs/", "/scripts/", "/tests/")
            if any(
                any(prefix in name for prefix in excluded_prefixes) or name.endswith("/uv.lock")
                for name in member_names
            ):
                raise RuntimeError("The source archive contains files excluded from distribution")
            metadata_member = next(
                member for member in members if member.name.endswith("/PKG-INFO")
            )
            metadata_file = archive.extractfile(metadata_member)
            if metadata_file is None:
                raise RuntimeError("The source archive has no package metadata")
            metadata_bytes = metadata_file.read()
            license_member = next(
                (member for member in members if member.name.endswith("/LICENSE")), None
            )
            license_file = archive.extractfile(license_member) if license_member else None
            license_text = license_file.read().decode("utf-8") if license_file else ""
    artifact_metadata = message_from_bytes(metadata_bytes)
    if artifact_metadata.get("Version") != expected_version:
        raise RuntimeError(f"Unexpected artifact version: {artifact_metadata.get('Version')}")
    if artifact_metadata.get("License-Expression") != "MIT" or "MIT License" not in license_text:
        raise RuntimeError("The release artifact is missing its MIT license metadata or file")


if __name__ == "__main__":
    main()
