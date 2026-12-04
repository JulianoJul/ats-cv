"""Tests for direct ATS-friendly DOCX rendering and structural constraints."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from ats_cv.loader import list_profile_ids, load_master_cv, load_profile
from ats_cv.merge import resolve_cv
from ats_cv.paths import ProjectPaths
from ats_cv.render_docx import render_docx
from ats_cv.validate_docx import validate_docx


def _example_paths() -> ProjectPaths:
    base = ProjectPaths.from_root()
    return ProjectPaths.from_root(master_cv_override=base.example_cv)


def test_render_docx_all_profiles_are_ats_clean(tmp_path: Path) -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    for pid in list_profile_ids(paths):
        cv = resolve_cv(master, load_profile(pid, paths))
        out_path = render_docx(cv, tmp_path / f"{cv.output_name}.docx")

        report = validate_docx(out_path, cv)
        failed = [c for c in report.checks if not c.passed]
        assert report.passed, f"DOCX validation failed for {pid}: {failed}"

        doc = Document(str(out_path))
        assert len(doc.tables) == 0
        assert len(doc.inline_shapes) == 0
        assert any(len(p.paragraph_format.tab_stops) > 0 for p in doc.paragraphs)


def test_validate_docx_catches_forbidden_tables(tmp_path: Path) -> None:
    paths = _example_paths()
    master = load_master_cv(paths)
    cv = resolve_cv(master, load_profile("data-entry-en", paths))
    out_path = render_docx(cv, tmp_path / "with_table.docx")

    doc = Document(str(out_path))
    doc.add_table(rows=1, cols=2)
    doc.save(str(out_path))

    report = validate_docx(out_path, cv)
    assert not report.passed
    table_check = next(c for c in report.checks if c.name == "No tables")
    assert not table_check.passed
