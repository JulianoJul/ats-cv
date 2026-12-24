"""Typer CLI for building, validating, listing, and extracting ATS CVs."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ats_cv.compile_pdf import compile_pdf
from ats_cv.loader import list_profile_ids, load_master_cv, load_profile
from ats_cv.merge import resolve_cv
from ats_cv.models import ResolvedCV
from ats_cv.paths import ProjectPaths
from ats_cv.render_docx import render_docx
from ats_cv.render_typst import write_typst_file
from ats_cv.validate_docx import validate_docx
from ats_cv.validate_pdf import ValidationReport, extract_pdf_text, validate_pdf

app = typer.Typer(
    name="cv",
    help="Single-source ATS CV generator (Typst PDF + python-docx DOCX).",
    no_args_is_help=True,
)
console = Console()


def _select_profiles(
    profile: str | None,
    all_profiles: bool,
    paths: ProjectPaths,
) -> list[str]:
    available = list_profile_ids(paths)
    if not available:
        console.print(f"[red]No profiles found in {paths.profiles_dir}.[/red]")
        raise typer.Exit(code=1)

    if all_profiles or profile is None:
        return available

    if profile not in available:
        console.print(f"[red]Unknown profile '{profile}'. Available: {', '.join(available)}[/red]")
        raise typer.Exit(code=1)
    return [profile]


def _build_single_profile(
    profile_id: str,
    paths: ProjectPaths,
    build_pdf: bool = True,
    build_docx: bool = True,
) -> tuple[ResolvedCV, Path | None, Path | None]:
    paths.ensure_output_dirs()
    master = load_master_cv(paths)
    profile_cfg = load_profile(profile_id, paths)
    cv = resolve_cv(master, profile_cfg)

    docx_path: Path | None = None
    pdf_path: Path | None = None

    if build_docx:
        docx_path = paths.dist_dir / f"{cv.output_name}.docx"
        render_docx(cv, docx_path)

    if build_pdf:
        typ_path = paths.build_dir / f"{cv.output_name}.typ"
        write_typst_file(cv, typ_path, paths=paths)
        pdf_path = paths.dist_dir / f"{cv.output_name}.pdf"
        compile_pdf(typ_path, pdf_path, docx_fallback_path=docx_path)

    return cv, pdf_path, docx_path


def _print_report(report: ValidationReport) -> None:
    console.print(f"[bold]{report.target}[/bold]")
    for check in report.checks:
        icon = "[green]✓[/green]" if check.passed else "[red]✗[/red]"
        detail = f" [dim]({check.detail})[/dim]" if check.detail else ""
        console.print(f"  {icon} {check.name}{detail}")


def _notice_if_example(paths: ProjectPaths) -> None:
    if paths.is_example_mode:
        console.print(
            "[dim]Using synthetic sample data/cv.example.yaml and data/profiles.example/ "
            "(copy them to data/cv.yaml and data/profiles/ to personalize).[/dim]"
        )


@app.command("list-profiles")
def list_profiles_cmd(
    data: Annotated[
        Path | None,
        typer.Option(
            "--data",
            "-d",
            help="Path to master CV YAML (defaults to data/cv.yaml, else data/cv.example.yaml).",
        ),
    ] = None,
    profiles: Annotated[
        Path | None,
        typer.Option(
            "--profiles",
            "-p",
            help=(
                "Path to profiles directory "
                "(defaults to data/profiles/, else data/profiles.example/)."
            ),
        ),
    ] = None,
) -> None:
    """List configured CV profiles and their output filenames."""
    paths = ProjectPaths.from_root(master_cv_override=data, profiles_dir_override=profiles)
    _notice_if_example(paths)
    ids = list_profile_ids(paths)
    table = Table(title="Configured CV Profiles")
    table.add_column("Profile ID", style="cyan", no_wrap=True)
    table.add_column("Lang", style="magenta", no_wrap=True)
    table.add_column("Target Title")
    table.add_column("Output Base", style="green")

    for pid in ids:
        cfg = load_profile(pid, paths)
        table.add_row(cfg.id, cfg.lang, cfg.title, f"dist/{cfg.output_name}.{{pdf,docx}}")

    console.print(table)


@app.command("build")
def build_cmd(
    profile: Annotated[
        str | None,
        typer.Argument(help="Profile ID to build (omit or pass --all for every profile)."),
    ] = None,
    all_profiles: Annotated[
        bool,
        typer.Option("--all", "-a", help="Build all configured profiles."),
    ] = False,
    data: Annotated[
        Path | None,
        typer.Option(
            "--data",
            "-d",
            help="Path to master CV YAML (defaults to data/cv.yaml, else data/cv.example.yaml).",
        ),
    ] = None,
    profiles: Annotated[
        Path | None,
        typer.Option(
            "--profiles",
            "-p",
            help=(
                "Path to profiles directory "
                "(defaults to data/profiles/, else data/profiles.example/)."
            ),
        ),
    ] = None,
    pdf_only: Annotated[
        bool,
        typer.Option("--pdf-only", help="Generate PDF only."),
    ] = False,
    docx_only: Annotated[
        bool,
        typer.Option("--docx-only", help="Generate DOCX only."),
    ] = False,
) -> None:
    """Build ATS-friendly PDF and DOCX outputs from master CV YAML."""
    if pdf_only and docx_only:
        console.print("[red]Cannot combine --pdf-only and --docx-only.[/red]")
        raise typer.Exit(code=1)

    paths = ProjectPaths.from_root(master_cv_override=data, profiles_dir_override=profiles)
    _notice_if_example(paths)
    selected = _select_profiles(profile, all_profiles, paths)

    for pid in selected:
        cv, pdf_path, docx_path = _build_single_profile(
            pid,
            paths,
            build_pdf=not docx_only,
            build_docx=not pdf_only,
        )
        outputs = [str(p.relative_to(paths.root)) for p in (pdf_path, docx_path) if p is not None]
        console.print(f"[green]Built[/green] [bold]{cv.profile_id}[/bold] → {', '.join(outputs)}")


@app.command("check")
def check_cmd(
    profile: Annotated[
        str | None,
        typer.Argument(help="Profile ID to validate (omit or pass --all for every profile)."),
    ] = None,
    all_profiles: Annotated[
        bool,
        typer.Option("--all", "-a", help="Validate all configured profiles."),
    ] = False,
    data: Annotated[
        Path | None,
        typer.Option(
            "--data",
            "-d",
            help="Path to master CV YAML (defaults to data/cv.yaml, else data/cv.example.yaml).",
        ),
    ] = None,
    profiles: Annotated[
        Path | None,
        typer.Option(
            "--profiles",
            "-p",
            help=(
                "Path to profiles directory "
                "(defaults to data/profiles/, else data/profiles.example/)."
            ),
        ),
    ] = None,
) -> None:
    """Run YAML/Pydantic, DOCX, and PDF ATS integrity checks."""
    paths = ProjectPaths.from_root(master_cv_override=data, profiles_dir_override=profiles)
    _notice_if_example(paths)
    selected = _select_profiles(profile, all_profiles, paths)

    overall_ok = True
    console.print("[bold cyan]ATS VALIDATION[/bold cyan]\n")

    master = load_master_cv(paths)
    console.print("[bold]DATA[/bold]")
    console.print("  [green]✓[/green] Master YAML parsed & Pydantic validated")

    for pid in selected:
        profile_cfg = load_profile(pid, paths)
        cv = resolve_cv(master, profile_cfg)
        console.print(f"\n[bold underline]Profile: {pid}[/bold underline]")

        docx_report = validate_docx(paths.dist_dir / f"{cv.output_name}.docx", cv)
        pdf_report = validate_pdf(paths.dist_dir / f"{cv.output_name}.pdf", cv)
        _print_report(docx_report)
        _print_report(pdf_report)

        if not (docx_report.passed and pdf_report.passed):
            overall_ok = False

    if overall_ok:
        console.print("\n[bold green]PASS[/bold green]")
    else:
        console.print("\n[bold red]FAIL[/bold red]")
        raise typer.Exit(code=1)


@app.command("extract")
def extract_cmd(
    profile: Annotated[str, typer.Argument(help="Profile ID whose built PDF text to extract.")],
    layout: Annotated[
        bool,
        typer.Option("--layout", "-l", help="Preserve physical layout (pdftotext -layout)."),
    ] = False,
    data: Annotated[
        Path | None,
        typer.Option(
            "--data",
            "-d",
            help="Path to master CV YAML (defaults to data/cv.yaml, else data/cv.example.yaml).",
        ),
    ] = None,
    profiles: Annotated[
        Path | None,
        typer.Option(
            "--profiles",
            "-p",
            help=(
                "Path to profiles directory "
                "(defaults to data/profiles/, else data/profiles.example/)."
            ),
        ),
    ] = None,
) -> None:
    """Extract and print plain text from a generated PDF via pdftotext."""
    paths = ProjectPaths.from_root(master_cv_override=data, profiles_dir_override=profiles)
    selected = _select_profiles(profile, False, paths)[0]
    cfg = load_profile(selected, paths)
    pdf_path = paths.dist_dir / f"{cfg.output_name}.pdf"
    if not pdf_path.exists():
        console.print(
            f"[red]PDF not found at {pdf_path}. Run `uv run cv build {selected}` first.[/red]"
        )
        raise typer.Exit(code=1)
    text = extract_pdf_text(pdf_path, layout=layout)
    typer.echo(text)


@app.command("clean")
def clean_cmd() -> None:
    """Clean intermediate build files."""
    paths = ProjectPaths.from_root()
    removed = 0
    if paths.build_dir.exists():
        for entry in paths.build_dir.iterdir():
            if entry.name == ".gitkeep":
                continue
            if entry.is_file():
                entry.unlink()
                removed += 1
    console.print(f"[green]Cleaned[/green] {removed} intermediate file(s) from build/.")
