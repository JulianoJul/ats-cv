"""Integration tests for the CLI and ATS validation pipeline."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from ats_cv.cli import app
from ats_cv.loader import load_master_cv, load_profile
from ats_cv.merge import resolve_cv
from ats_cv.paths import ProjectPaths
from ats_cv.validate_pdf import FORBIDDEN_PUA_BULLETS, validate_pdf

runner = CliRunner()


def test_cli_list_profiles() -> None:
    paths = ProjectPaths.from_root()
    result = runner.invoke(
        app,
        [
            "list-profiles",
            "--data",
            str(paths.example_cv),
            "--profiles",
            str(paths.example_profiles_dir),
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert "data-entry-en" in result.stdout
    assert "data-analyst-en" in result.stdout
    assert "applied-ai-en" in result.stdout
    assert "software-eng-en" in result.stdout


def test_cli_build_check_and_extract_all() -> None:
    paths = ProjectPaths.from_root()
    example_arg = str(paths.example_cv)

    build_res = runner.invoke(app, ["build", "--all", "--data", example_arg])
    assert build_res.exit_code == 0, build_res.stdout

    expected_stems = [
        "Alex_Rivera_Data_Entry_EN",
        "Alex_Rivera_Data_Analyst_EN",
        "Alex_Rivera_Applied_AI_EN",
        "Alex_Rivera_Software_Engineer_EN",
    ]
    for stem in expected_stems:
        assert (paths.dist_dir / f"{stem}.pdf").exists()
        assert (paths.dist_dir / f"{stem}.docx").exists()

    check_res = runner.invoke(app, ["check", "--all", "--data", example_arg])
    assert check_res.exit_code == 0, check_res.stdout
    assert "PASS" in check_res.stdout

    extract_res = runner.invoke(app, ["extract", "data-entry-en", "--data", example_arg])
    assert extract_res.exit_code == 0, extract_res.stdout
    assert "Alex Rivera" in extract_res.stdout
    assert "alexrivera.example.dev" in extract_res.stdout
    assert "•" in extract_res.stdout
    for bad in FORBIDDEN_PUA_BULLETS:
        assert bad not in extract_res.stdout

    layout_res = runner.invoke(
        app,
        ["extract", "data-analyst-en", "--layout", "--data", example_arg],
    )
    assert layout_res.exit_code == 0, layout_res.stdout
    assert "Northstar Logistics Co." in layout_res.stdout

    ai_res = runner.invoke(app, ["extract", "applied-ai-en", "--data", example_arg])
    assert ai_res.exit_code == 0, ai_res.stdout
    assert "PromptGate" in ai_res.stdout
    assert "FastAPI" in ai_res.stdout

    swe_res = runner.invoke(app, ["extract", "software-eng-en", "--data", example_arg])
    assert swe_res.exit_code == 0, swe_res.stdout
    assert "GeoSketch" in swe_res.stdout
    assert "TypeScript" in swe_res.stdout


def test_validate_pdf_reports_missing_file(tmp_path: Path) -> None:
    base = ProjectPaths.from_root()
    paths = ProjectPaths.from_root(master_cv_override=base.example_cv)
    master = load_master_cv(paths)
    cv = resolve_cv(master, load_profile("data-entry-en", paths))
    report = validate_pdf(tmp_path / "missing.pdf", cv)
    assert not report.passed
    assert report.checks[0].name == "PDF generated"
    assert not report.checks[0].passed
