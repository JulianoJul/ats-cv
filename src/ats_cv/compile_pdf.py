"""Compile Typst source files into native-text ATS-friendly PDFs."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def discover_font_paths() -> list[str]:
    """Return existing system/user font directories so Typst finds Liberation Sans."""
    candidates = [
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".local" / "share" / "fonts",
        Path.home() / ".fonts",
    ]
    return [str(path) for path in candidates if path.exists()]


def compile_typst_pdf(typ_path: Path, pdf_path: Path, font_paths: list[str] | None = None) -> Path:
    """Compile a .typ file to PDF using the Python typst package."""
    import typst  # Imported lazily so LibreOffice fallback remains cleanly decoupled.

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_fonts = font_paths if font_paths is not None else discover_font_paths()
    typst.compile(
        str(typ_path),
        output=str(pdf_path),
        font_paths=resolved_fonts,
    )
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise RuntimeError(f"Typst compilation produced no PDF at {pdf_path}")
    return pdf_path


def compile_libreoffice_fallback_pdf(docx_path: Path, pdf_path: Path) -> Path:
    """Fallback PDF export via headless LibreOffice if Typst is unavailable."""
    if not shutil.which("libreoffice"):
        raise RuntimeError("LibreOffice fallback requested, but 'libreoffice' is not installed.")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo-ats-cv-") as tmp_dir:
        profile_uri = f"file://{tmp_dir}/profile-{os.getpid()}"
        subprocess.run(
            [
                "libreoffice",
                f"-env:UserInstallation={profile_uri}",
                "--headless",
                "--convert-to",
                "pdf:writer_pdf_Export",
                "--outdir",
                str(pdf_path.parent.resolve()),
                str(docx_path.resolve()),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    generated = pdf_path.parent / f"{docx_path.stem}.pdf"
    if generated.resolve() != pdf_path.resolve() and generated.exists():
        generated.replace(pdf_path)
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise RuntimeError(f"LibreOffice fallback produced no PDF at {pdf_path}")
    return pdf_path


def compile_pdf(
    typ_path: Path,
    pdf_path: Path,
    docx_fallback_path: Path | None = None,
) -> Path:
    """Compile PDF using Typst (primary), falling back to LibreOffice only if Typst fails."""
    try:
        return compile_typst_pdf(typ_path, pdf_path)
    except Exception:
        if docx_fallback_path is not None and docx_fallback_path.exists():
            return compile_libreoffice_fallback_pdf(docx_fallback_path, pdf_path)
        raise
