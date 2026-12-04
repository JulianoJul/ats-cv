"""Unit tests for Pydantic models, YAML loaders, and profile merging."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from ats_cv.loader import list_profile_ids, load_master_cv, load_profile
from ats_cv.merge import resolve_cv
from ats_cv.models import ProfileConfig, normalize_link
from ats_cv.paths import ProjectPaths


def _example_paths() -> ProjectPaths:
    base = ProjectPaths.from_root()
    return ProjectPaths.from_root(master_cv_override=base.example_cv)


def test_normalize_link_variants() -> None:
    assert normalize_link(None) is None
    assert normalize_link("   ") is None
    assert normalize_link("github.com/alexrivera-example/") == (
        "github.com/alexrivera-example",
        "https://github.com/alexrivera-example",
    )
    assert normalize_link("https://alexrivera.example.dev/") == (
        "alexrivera.example.dev",
        "https://alexrivera.example.dev/",
    )


def test_paths_fallback_to_example_when_cv_yaml_absent(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    example_file = data_dir / "cv.example.yaml"
    example_file.write_text("placeholder: true\n", encoding="utf-8")

    paths = ProjectPaths.from_root(root=tmp_path)
    assert paths.using_example_cv is True
    assert paths.resolve_master_cv() == example_file

    personal_file = data_dir / "cv.yaml"
    personal_file.write_text("placeholder: true\n", encoding="utf-8")
    assert paths.using_example_cv is False
    assert paths.resolve_master_cv() == personal_file


def test_configured_profiles_exist_and_resolve() -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    profile_ids = list_profile_ids(paths)
    assert profile_ids == ["analista-datos-es", "data-analyst-en", "data-entry-en"]

    expected_outputs = {
        "data-entry-en": ("Alex_Rivera_Data_Entry_EN", "Alex Rivera", "en"),
        "data-analyst-en": ("Alex_Rivera_Data_Analyst_EN", "Alex Rivera", "en"),
        "analista-datos-es": (
            "Alex_Rivera_Analista_Datos_ES",
            "Alex Mateo Rivera Morales",
            "es",
        ),
    }

    for pid, (output_name, expected_name, expected_lang) in expected_outputs.items():
        cfg = load_profile(pid, paths)
        cv = resolve_cv(master, cfg)
        assert cv.output_name == output_name
        assert cv.personal.name == expected_name
        assert cv.lang == expected_lang
        assert cv.personal.phone == "+1 555-010-2026"
        assert str(cv.personal.email) == "alex.rivera@example.com"
        assert cv.personal.linkedin is not None
        assert cv.personal.linkedin.display == "linkedin.com/in/alex-rivera-example"
        assert cv.personal.github is not None
        assert cv.personal.github.display == "github.com/alexrivera-example"
        assert cv.personal.portfolio is not None
        assert cv.personal.portfolio.display == "alexrivera.example.dev"
        assert cv.personal.portfolio.url == "https://alexrivera.example.dev"

        edu_degrees = [e.degree.lower() for e in cv.education]
        if expected_lang == "en":
            assert all("high school" not in deg and "bachiller" not in deg for deg in edu_degrees)
        else:
            assert any("bachiller" in deg for deg in edu_degrees)


def test_resolve_cv_rejects_unknown_references() -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    base = load_profile("data-entry-en", paths)

    bad_summary = base.model_copy(update={"summary_key": "nonexistent"})
    with pytest.raises(ValueError, match="unknown summary_key"):
        resolve_cv(master, bad_summary)

    bad_skill = base.model_copy(update={"skill_groups": ["nonexistent"]})
    with pytest.raises(ValueError, match="unknown skill_group"):
        resolve_cv(master, bad_skill)

    bad_project = base.model_copy(update={"project_ids": ["nonexistent"]})
    with pytest.raises(ValueError, match="unknown project"):
        resolve_cv(master, bad_project)

    bad_edu = base.model_copy(update={"education_ids": ["nonexistent"]})
    with pytest.raises(ValueError, match="unknown education"):
        resolve_cv(master, bad_edu)


def test_profile_config_rejects_invalid_output_name() -> None:
    base_data = load_profile("data-entry-en").model_dump()
    base_data["output_name"] = "dist/bad.pdf"
    with pytest.raises(ValidationError):
        ProfileConfig.model_validate(base_data)
