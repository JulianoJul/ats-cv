"""Tests for Typst template rendering, escaping, and PDF compilation."""

from __future__ import annotations

from pathlib import Path

from ats_cv.compile_pdf import compile_typst_pdf
from ats_cv.loader import list_profile_ids, load_master_cv, load_profile
from ats_cv.merge import resolve_cv
from ats_cv.paths import ProjectPaths
from ats_cv.render_typst import render_typst_source, typst_str, write_typst_file
from ats_cv.validate_pdf import validate_pdf


def _example_paths() -> ProjectPaths:
    base = ProjectPaths.from_root()
    return ProjectPaths.from_root(master_cv_override=base.example_cv)


def test_typst_str_escapes_special_characters() -> None:
    raw = 'Hello "World" \\ #@$*_// [x]\nLine2\tTab'
    encoded = typst_str(raw)
    assert encoded.startswith('"') and encoded.endswith('"')
    assert '\\"World\\"' in encoded
    assert "\\\\" in encoded
    assert "\\n" in encoded
    assert "\\t" in encoded


def test_render_typst_contains_expected_layout_and_links() -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    for pid in list_profile_ids(paths):
        cv = resolve_cv(master, load_profile(pid, paths))
        source = render_typst_source(cv, paths=paths)
        assert 'paper: "us-letter"' in source
        assert 'font: "Liberation Sans"' in source
        assert "marker: [•]" in source
        assert "mailto:alex.rivera@example.com" in source
        assert "https://linkedin.com/in/alex-rivera-example" in source
        assert "https://github.com/alexrivera-example" in source
        assert "https://alexrivera.example.dev" in source


def test_typst_compiles_clean_single_page_pdf(tmp_path: Path) -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    for pid in list_profile_ids(paths):
        cv = resolve_cv(master, load_profile(pid, paths))
        typ_file = write_typst_file(cv, tmp_path / f"{pid}.typ", paths=paths)
        pdf_file = compile_typst_pdf(typ_file, tmp_path / f"{pid}.pdf")

        report = validate_pdf(pdf_file, cv)
        failed = [c for c in report.checks if not c.passed]
        assert report.passed, f"PDF validation failed for {pid}: {failed}"
