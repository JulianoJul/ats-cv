"""Filesystem path helpers for the ats-cv project."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


def default_project_root() -> Path:
    """Return the root directory of the ats-cv repository."""
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ProjectPaths:
    """Resolved project directory paths."""

    root: Path
    master_cv_override: Path | None = None
    profiles_dir_override: Path | None = None

    @classmethod
    def from_root(
        cls,
        root: Path | None = None,
        master_cv_override: Path | None = None,
        profiles_dir_override: Path | None = None,
    ) -> ProjectPaths:
        resolved_override = (
            master_cv_override.resolve() if master_cv_override is not None else None
        )
        resolved_profiles_override = (
            profiles_dir_override.resolve() if profiles_dir_override is not None else None
        )
        return cls(
            root=(root or default_project_root()).resolve(),
            master_cv_override=resolved_override,
            profiles_dir_override=resolved_profiles_override,
        )

    @property
    def data_dir(self) -> Path:
        return self.root / "data"

    @property
    def master_cv(self) -> Path:
        if self.master_cv_override is not None:
            return self.master_cv_override
        return self.data_dir / "cv.yaml"

    @property
    def example_cv(self) -> Path:
        return self.data_dir / "cv.example.yaml"

    @property
    def example_profiles_dir(self) -> Path:
        return self.data_dir / "profiles.example"

    def resolve_master_cv(self) -> Path:
        """Return explicit override, personal data/cv.yaml, or synthetic data/cv.example.yaml."""
        if self.master_cv_override is not None:
            return self.master_cv_override
        personal = self.data_dir / "cv.yaml"
        if personal.exists():
            return personal
        if self.example_cv.exists():
            return self.example_cv
        return personal

    @property
    def using_example_cv(self) -> bool:
        """True when falling back to data/cv.example.yaml because data/cv.yaml is absent."""
        return (
            self.master_cv_override is None
            and not (self.data_dir / "cv.yaml").exists()
            and self.example_cv.exists()
        )

    @property
    def is_example_mode(self) -> bool:
        """True when using the synthetic example CV either by fallback or explicit --data."""
        if self.using_example_cv:
            return True
        return (
            self.master_cv_override is not None
            and self.master_cv_override.resolve() == self.example_cv.resolve()
        )

    def resolve_profiles_dir(self) -> Path:
        """Resolve profile directory with explicit override, example mode, and local fallback."""
        if self.profiles_dir_override is not None:
            return self.profiles_dir_override
        # INVARIANT: Example CV runs must pair with synthetic profiles, never local personal ones.
        if self.is_example_mode:
            return self.example_profiles_dir
        personal_profiles = self.data_dir / "profiles"
        if personal_profiles.exists() and any(personal_profiles.glob("*.yaml")):
            return personal_profiles
        return self.example_profiles_dir

    @property
    def profiles_dir(self) -> Path:
        return self.resolve_profiles_dir()

    @property
    def templates_dir(self) -> Path:
        return self.root / "templates"

    @property
    def typst_template(self) -> Path:
        return self.templates_dir / "ats.typ.j2"

    @property
    def build_dir(self) -> Path:
        return self.root / "build"

    @property
    def dist_dir(self) -> Path:
        return self.root / "dist"

    def ensure_output_dirs(self) -> None:
        self.build_dir.mkdir(parents=True, exist_ok=True)
        self.dist_dir.mkdir(parents=True, exist_ok=True)
