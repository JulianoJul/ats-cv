"""Unit tests for Pydantic models, YAML loaders, and profile merging."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from ats_cv.loader import list_profile_ids, load_master_cv, load_profile
from ats_cv.merge import resolve_cv
from ats_cv.models import (
    AdditionalLabels,
    ExperienceSelection,
    ProfileConfig,
    SectionHeadings,
    normalize_link,
)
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
    example_profiles = data_dir / "profiles.example"
    example_profiles.mkdir()
    (example_profiles / "sample.yaml").write_text("id: sample\n", encoding="utf-8")

    paths = ProjectPaths.from_root(root=tmp_path)
    assert paths.using_example_cv is True
    assert paths.is_example_mode is True
    assert paths.resolve_master_cv() == example_file
    assert paths.profiles_dir == example_profiles

    personal_file = data_dir / "cv.yaml"
    personal_file.write_text("placeholder: true\n", encoding="utf-8")
    assert paths.using_example_cv is False
    assert paths.is_example_mode is False
    assert paths.resolve_master_cv() == personal_file
    # Falls back to profiles.example when personal data/profiles/ does not exist yet.
    assert paths.profiles_dir == example_profiles

    personal_profiles = data_dir / "profiles"
    personal_profiles.mkdir()
    (personal_profiles / "personal.yaml").write_text("id: personal\n", encoding="utf-8")
    assert paths.profiles_dir == personal_profiles

    # Explicit --data data/cv.example.yaml pairs with data/profiles.example/.
    explicit_example = ProjectPaths.from_root(root=tmp_path, master_cv_override=example_file)
    assert explicit_example.is_example_mode is True
    assert explicit_example.profiles_dir == example_profiles

    # Explicit --profiles override always wins.
    custom_profiles = tmp_path / "custom-profiles"
    custom_profiles.mkdir()
    explicit_profiles = ProjectPaths.from_root(
        root=tmp_path,
        master_cv_override=example_file,
        profiles_dir_override=custom_profiles,
    )
    assert explicit_profiles.profiles_dir == custom_profiles.resolve()


def test_configured_profiles_exist_and_resolve() -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    profile_ids = list_profile_ids(paths)
    assert profile_ids == [
        "applied-ai-en",
        "data-analyst-en",
        "data-entry-en",
        "software-eng-en",
    ]

    expected_outputs = {
        "data-entry-en": ("Alex_Rivera_Data_Entry_EN", "Alex Rivera", "en"),
        "data-analyst-en": ("Alex_Rivera_Data_Analyst_EN", "Alex Rivera", "en"),
        "applied-ai-en": ("Alex_Rivera_Applied_AI_EN", "Alex Rivera", "en"),
        "software-eng-en": ("Alex_Rivera_Software_Engineer_EN", "Alex Rivera", "en"),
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
        assert all("high school" not in deg and "bachiller" not in deg for deg in edu_degrees)


def test_bilingual_spanish_profile_resolves_inline() -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    es_profile = ProfileConfig(
        id="analista-datos-es",
        lang="es",
        output_name="Alex_Rivera_Analista_Datos_ES",
        name_variant="full",
        title="Analista de Datos | Visualización y Automatización",
        summary_key="analista_datos_es",
        skill_groups=["analytics_visualization", "data_preparation", "databases_analytics"],
        experience=[
            ExperienceSelection(
                id="northstar_intern",
                bullet_set="analista_datos_es",
                max_bullets=4,
            )
        ],
        project_ids=["ledgerflow_analytics", "metricpulse_store"],
        education_ids=["bs_info_systems", "as_business_it", "high_school"],
        include_competencies=True,
        section_headings=SectionHeadings(
            summary="Perfil Profesional",
            skills="Habilidades Técnicas",
            experience="Experiencia Profesional",
            projects="Proyectos Relevantes",
            education="Formación Académica",
            additional="Competencias, Idiomas y Disponibilidad",
        ),
        additional_labels=AdditionalLabels(
            languages="Idiomas",
            availability="Disponibilidad",
            competencies="Competencias",
        ),
    )

    cv = resolve_cv(master, es_profile)
    assert cv.lang == "es"
    assert cv.personal.name == "Alex Mateo Rivera Morales"
    assert cv.competencies is not None
    assert any("bachiller" in edu.degree.lower() for edu in cv.education)
    assert "Español (Nativo)" in cv.languages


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
    paths = _example_paths()
    base_data = load_profile("data-entry-en", paths).model_dump()
    base_data["output_name"] = "dist/bad.pdf"
    with pytest.raises(ValidationError):
        ProfileConfig.model_validate(base_data)
