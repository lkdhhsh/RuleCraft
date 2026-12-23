"""Load RuleCraft configuration, rules, and skills into the workspace IR."""

from __future__ import annotations

import hashlib
import re
import tomllib
from collections.abc import Iterable
from pathlib import Path, PureWindowsPath
from typing import Any

import yaml
from pydantic import ValidationError

from rulecraft.core.models import RuleCraftConfig, RuleDoc, SkillDoc, WorkspaceIR
from rulecraft.exceptions import AssetLoadError, ConfigLoadError

_FRONTMATTER_PATTERN = re.compile(
    r"\A---\s*\r?\n(?P<metadata>.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL
)


def load_config(path: Path) -> RuleCraftConfig:
    """Load and validate a ``rulecraft.toml`` file."""
    try:
        config_path = path.expanduser().resolve()
    except (OSError, RuntimeError) as exc:
        raise ConfigLoadError(f"Cannot resolve configuration path at {path}: {exc}") from exc
    try:
        with config_path.open("rb") as config_file:
            raw_config = tomllib.load(config_file)
    except OSError as exc:
        raise ConfigLoadError(f"Cannot read configuration at {config_path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigLoadError(f"Invalid TOML in {config_path}: {exc}") from exc

    try:
        return RuleCraftConfig.model_validate(raw_config)
    except ValidationError as exc:
        raise ConfigLoadError(f"Invalid configuration in {config_path}: {exc}") from exc


def load_workspace(root: Path) -> WorkspaceIR:
    """Load the project configuration and all supported ``.ai`` assets."""
    try:
        project_root = root.expanduser().resolve()
    except (OSError, RuntimeError) as exc:
        raise ConfigLoadError(f"Cannot resolve project root at {root}: {exc}") from exc
    config_path = project_root / "rulecraft.toml"
    try:
        resolved_config_path = config_path.resolve()
    except (OSError, RuntimeError) as exc:
        raise ConfigLoadError(f"Cannot resolve configuration at {config_path}: {exc}") from exc
    if not resolved_config_path.is_relative_to(project_root):
        raise ConfigLoadError("rulecraft.toml must resolve within the project root")
    config = load_config(config_path)
    source_dir_value = config.project.source_dir
    source_dir = Path(source_dir_value)
    if source_dir.is_absolute() or PureWindowsPath(source_dir_value).drive:
        raise ConfigLoadError("project.source_dir must be relative to the project root")

    try:
        asset_root = (project_root / source_dir).resolve()
    except (OSError, RuntimeError) as exc:
        raise ConfigLoadError(f"Cannot resolve project.source_dir: {exc}") from exc
    if not asset_root.is_relative_to(project_root):
        raise ConfigLoadError("project.source_dir must resolve within the project root")
    rules_root = asset_root / "rules"
    skills_root = asset_root / "skills"
    _ensure_asset_path_within_root(rules_root, project_root, "rule")
    _ensure_asset_path_within_root(skills_root, project_root, "skill")
    rules = _load_rules(rules_root, project_root) if rules_root.is_dir() else ()
    skills = _load_skills(skills_root, project_root) if skills_root.is_dir() else ()
    _ensure_unique(((rule.id, rule.source_path) for rule in rules), "rule id")
    _ensure_unique(((skill.name, skill.entry_file) for skill in skills), "skill name")

    return WorkspaceIR(root=project_root, config=config, rules=rules, skills=skills)


def _load_rules(rules_root: Path, project_root: Path) -> tuple[RuleDoc, ...]:
    _ensure_asset_path_within_root(rules_root, project_root, "rule")
    try:
        rule_paths = sorted(rules_root.rglob("*.md"))
    except OSError as exc:
        raise AssetLoadError(f"Cannot scan rule assets in {rules_root}: {exc}") from exc
    rules: list[RuleDoc] = []
    for path in rule_paths:
        _ensure_asset_path_within_root(path, project_root, "rule")
        raw_bytes = _read_bytes(path, "rule")
        text = _decode(raw_bytes, path, "rule")
        metadata, body = _parse_frontmatter(text, path, "rule")
        metadata["body"] = body
        metadata["source_path"] = path
        metadata["content_hash"] = hashlib.sha256(raw_bytes).hexdigest()
        try:
            rules.append(RuleDoc.model_validate(metadata))
        except ValidationError as exc:
            raise AssetLoadError(f"Invalid rule in {path}: {exc}") from exc
    return tuple(rules)


def _load_skills(skills_root: Path, project_root: Path) -> tuple[SkillDoc, ...]:
    _ensure_asset_path_within_root(skills_root, project_root, "skill")
    try:
        skill_dirs = sorted(path for path in skills_root.iterdir() if path.is_dir())
    except OSError as exc:
        raise AssetLoadError(f"Cannot scan skill assets in {skills_root}: {exc}") from exc
    skills: list[SkillDoc] = []
    for skill_dir in skill_dirs:
        _ensure_asset_path_within_root(skill_dir, project_root, "skill")
        entry_file = skill_dir / "SKILL.md"
        if not entry_file.is_file():
            continue
        try:
            file_paths = tuple(sorted(path for path in skill_dir.rglob("*") if path.is_file()))
        except OSError as exc:
            raise AssetLoadError(f"Cannot scan skill assets in {skill_dir}: {exc}") from exc
        for path in file_paths:
            _ensure_asset_path_within_root(path, project_root, "skill")
        hash_builder = hashlib.sha256()
        for path in file_paths:
            relative_path = path.relative_to(skill_dir).as_posix().encode("utf-8")
            content = _read_bytes(path, "skill")
            hash_builder.update(len(relative_path).to_bytes(8, "big"))
            hash_builder.update(relative_path)
            hash_builder.update(len(content).to_bytes(8, "big"))
            hash_builder.update(content)

        entry_bytes = _read_bytes(entry_file, "skill")
        text = _decode(entry_bytes, entry_file, "skill")
        metadata, _ = _parse_frontmatter(text, entry_file, "skill")
        declared_name = metadata.get("name")
        if declared_name != skill_dir.name:
            raise AssetLoadError(
                f"Skill name in {entry_file} must match its directory name ({skill_dir.name!r})"
            )
        extra_files = tuple(path for path in file_paths if path != entry_file)
        metadata.update(
            source_dir=skill_dir,
            entry_file=entry_file,
            extra_files=extra_files,
            content_hash=hash_builder.hexdigest(),
        )
        try:
            skills.append(SkillDoc.model_validate(metadata))
        except ValidationError as exc:
            raise AssetLoadError(f"Invalid skill in {entry_file}: {exc}") from exc
    return tuple(skills)


def _ensure_asset_path_within_root(path: Path, project_root: Path, asset_kind: str) -> None:
    try:
        resolved_path = path.resolve()
    except (OSError, RuntimeError) as exc:
        raise AssetLoadError(f"Cannot resolve {asset_kind} asset at {path}: {exc}") from exc
    if not resolved_path.is_relative_to(project_root):
        raise AssetLoadError(f"{asset_kind.capitalize()} asset escapes the project root: {path}")


def _parse_frontmatter(text: str, path: Path, asset_kind: str) -> tuple[dict[str, Any], str]:
    match = _FRONTMATTER_PATTERN.match(text)
    if match is None:
        raise AssetLoadError(
            f"{asset_kind.capitalize()} file must start with YAML frontmatter: {path}"
        )
    try:
        metadata = yaml.safe_load(match.group("metadata"))
    except yaml.YAMLError as exc:
        raise AssetLoadError(f"Invalid YAML frontmatter in {path}: {exc}") from exc
    if not isinstance(metadata, dict):
        raise AssetLoadError(f"YAML frontmatter in {path} must be a mapping")
    body = text[match.end() :]
    return metadata, body


def _read_bytes(path: Path, asset_kind: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise AssetLoadError(f"Cannot read {asset_kind} asset at {path}: {exc}") from exc


def _decode(raw_bytes: bytes, path: Path, asset_kind: str) -> str:
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssetLoadError(f"{asset_kind.capitalize()} asset must be UTF-8: {path}") from exc


def _ensure_unique(items: Iterable[tuple[str, Path]], label: str) -> None:
    seen: dict[str, Path] = {}
    for value, path in items:
        if value in seen:
            raise AssetLoadError(f"Duplicate {label} {value!r} in {seen[value]} and {path}")
        seen[value] = path
