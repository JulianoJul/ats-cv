"""YAML loading utilities for master CV data and profile overlays."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ats_cv.models import MasterCV, ProfileConfig
from ats_cv.paths import ProjectPaths


def _read_yaml_mapping(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"YAML file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}")
    return data


def load_master_cv(
    paths: ProjectPaths | None = None,
    data_path: Path | None = None,
) -> MasterCV:
    """Load and validate master CV data from an explicit path, cv.yaml, or cv.example.yaml."""
    resolved_paths = paths or ProjectPaths.from_root()
    target = data_path.resolve() if data_path is not None else resolved_paths.resolve_master_cv()
    raw = _read_yaml_mapping(target)
    return MasterCV.model_validate(raw)


def list_profile_ids(paths: ProjectPaths | None = None) -> list[str]:
    resolved_paths = paths or ProjectPaths.from_root()
    if not resolved_paths.profiles_dir.exists():
        return []
    return sorted(p.stem for p in resolved_paths.profiles_dir.glob("*.yaml"))


def load_profile(profile_id: str, paths: ProjectPaths | None = None) -> ProfileConfig:
    resolved_paths = paths or ProjectPaths.from_root()
    profile_path = resolved_paths.profiles_dir / f"{profile_id}.yaml"
    raw = _read_yaml_mapping(profile_path)
    profile = ProfileConfig.model_validate(raw)
    if profile.id != profile_id:
        raise ValueError(
            f"Profile file '{profile_path.name}' declares id '{profile.id}', "
            f"expected '{profile_id}'"
        )
    return profile
