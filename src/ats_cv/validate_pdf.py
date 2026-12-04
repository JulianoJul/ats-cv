"""ATS structural and text-extraction validation for generated PDFs."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from ats_cv.models import ResolvedCV

FORBIDDEN_PUA_BULLETS = ("\uf0b7", "\uf0a7", "\uf076", "\uf0d8", "\uf0fc")
HIGH_SCHOOL_TERMS = ("bachiller", "high school", "secondary school")


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class ValidationReport:
    target: str
    checks: list[CheckResult] = field(default_factory=list)

    def add(self, name: str, passed: bool, detail: str = "") -> None:
        self.checks.append(CheckResult(name=name, passed=passed, detail=detail))

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)


def run_poppler(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return proc.stdout


def extract_pdf_text(pdf_path: Path, layout: bool = False) -> str:
    cmd = ["pdftotext"]
    if layout:
        cmd.append("-layout")
    cmd.extend([str(pdf_path), "-"])
    return run_poppler(cmd)


def parse_pdfinfo(pdf_path: Path) -> dict[str, str]:
    output = run_poppler(["pdfinfo", str(pdf_path)])
    info: dict[str, str] = {}
    for line in output.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            info[key.strip()] = value.strip()
    return info


def parse_pdffonts(pdf_path: Path) -> list[dict[str, str]]:
    output = run_poppler(["pdffonts", str(pdf_path)])
    lines = [line for line in output.splitlines() if line.strip()]
    if len(lines) < 3:
        return []
    fonts: list[dict[str, str]] = []
    for line in lines[2:]:
        # Columns: name | type | encoding | emb | sub | uni | object ID
        match = re.search(r"\s+(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$", line)
        if match:
            emb, sub, uni = match.groups()
            fonts.append(
                {
                    "raw": line.strip(),
                    "emb": emb,
                    "sub": sub,
                    "uni": uni,
                }
            )
    return fonts


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def validate_pdf(pdf_path: Path, cv: ResolvedCV) -> ValidationReport:
    """Validate page count, Letter size, embedded fonts, bullets, contact, and reading order."""
    report = ValidationReport(target=f"PDF ({pdf_path.name})")

    exists = pdf_path.exists() and pdf_path.stat().st_size > 0
    report.add("PDF generated", exists, str(pdf_path))
    if not exists:
        return report

    # pdfinfo checks: 1 page & US Letter (612 x 792 pts)
    info = parse_pdfinfo(pdf_path)
    pages_raw = info.get("Pages", "")
    report.add("Single page (1 page)", pages_raw == "1", f"Pages={pages_raw!r}")

    size_raw = info.get("Page size", "")
    size_match = re.search(r"(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*pts", size_raw)
    is_letter = False
    if size_match:
        width_pt = float(size_match.group(1))
        height_pt = float(size_match.group(2))
        is_letter = abs(width_pt - 612.0) <= 1.0 and abs(height_pt - 792.0) <= 1.0
    report.add("US Letter size (612 x 792 pts)", is_letter, size_raw)

    # pdffonts checks: all fonts embedded
    fonts = parse_pdffonts(pdf_path)
    all_embedded = bool(fonts) and all(f["emb"] == "yes" for f in fonts)
    report.add("All fonts embedded", all_embedded, f"{len(fonts)} font(s)")

    # pdftotext extraction
    text = extract_pdf_text(pdf_path, layout=False)
    layout_text = extract_pdf_text(pdf_path, layout=True)
    report.add(
        "Text extraction succeeded",
        bool(text.strip()) and bool(layout_text.strip()),
        f"{len(text)} chars",
    )

    # Clean Unicode bullets, zero Symbol/PUA garbage glyphs
    bad_glyphs = [g for g in FORBIDDEN_PUA_BULLETS if g in text or g in layout_text]
    report.add(
        "No Symbol/PUA garbage bullets",
        not bad_glyphs,
        f"found={bad_glyphs!r}" if bad_glyphs else "clean",
    )
    report.add("Clean Unicode bullets (•) present", "•" in text, "")

    # Contact & key metadata presence
    text_norm = _normalize_whitespace(text).lower()
    report.add("Name found", cv.personal.name.lower() in text_norm, cv.personal.name)
    report.add("Email found", str(cv.personal.email).lower() in text_norm, str(cv.personal.email))
    report.add("Phone found", cv.personal.phone in text, cv.personal.phone)
    report.add(
        "Location found",
        cv.personal.location.lower() in text_norm,
        cv.personal.location,
    )
    report.add(
        "Languages found",
        all(lang.lower() in text_norm for lang in cv.languages),
        ", ".join(cv.languages),
    )
    report.add(
        "Availability found",
        cv.availability.lower() in text_norm,
        cv.availability,
    )

    if cv.personal.linkedin:
        report.add(
            "LinkedIn found",
            cv.personal.linkedin.display.lower() in text_norm,
            cv.personal.linkedin.display,
        )
    if cv.personal.github:
        report.add(
            "GitHub found",
            cv.personal.github.display.lower() in text_norm,
            cv.personal.github.display,
        )
    if cv.personal.portfolio:
        report.add(
            "Portfolio URL found",
            cv.personal.portfolio.display.lower() in text_norm,
            cv.personal.portfolio.display,
        )

    # Section headings presence and strict linear reading order
    expected_headings = cv.section_headings.ordered_list(has_projects=bool(cv.projects))
    positions: list[int] = []
    missing_headings: list[str] = []
    for heading in expected_headings:
        pos = text_norm.find(heading.lower())
        if pos == -1:
            missing_headings.append(heading)
        else:
            positions.append(pos)

    report.add(
        "All section headings found",
        not missing_headings,
        f"missing={missing_headings}" if missing_headings else f"{len(expected_headings)} sections",
    )
    in_order = len(positions) == len(expected_headings) and positions == sorted(positions)
    report.add("Linear reading order preserved", in_order, f"positions={positions}")

    # Experience, projects, education content integrity
    exp_ok = all(
        item.company.lower() in text_norm and item.role.lower() in text_norm
        for item in cv.experience
    )
    report.add("Experience entries found", exp_ok, "")

    proj_ok = all(proj.name.lower() in text_norm for proj in cv.projects)
    report.add("Project entries found", proj_ok, "")

    edu_ok = all(edu.institution.lower() in text_norm for edu in cv.education)
    report.add("Education entries found", edu_ok, "")

    edu_heading_pos = text_norm.find(cv.section_headings.education.lower())
    additional_heading_pos = text_norm.find(cv.section_headings.additional.lower())
    edu_periods_ordered = (
        edu_heading_pos != -1
        and additional_heading_pos > edu_heading_pos
        and all(
            edu_heading_pos
            < text_norm.find(edu.period.lower(), edu_heading_pos)
            < additional_heading_pos
            for edu in cv.education
        )
    )
    report.add(
        "Education dates within Education section",
        edu_periods_ordered,
        ", ".join(edu.period for edu in cv.education),
    )

    exp_heading_pos = text_norm.find(cv.section_headings.experience.lower())
    next_after_exp = (
        text_norm.find(cv.section_headings.projects.lower()) if cv.projects else edu_heading_pos
    )
    exp_dates_ordered = (
        exp_heading_pos != -1
        and next_after_exp > exp_heading_pos
        and all(
            exp_heading_pos < text_norm.find(item.start.lower(), exp_heading_pos) < next_after_exp
            and exp_heading_pos
            < text_norm.find(item.end.lower(), exp_heading_pos)
            < next_after_exp
            for item in cv.experience
        )
    )
    report.add("Experience dates within Experience section", exp_dates_ordered, "")

    # Ensure EN profiles omit secondary/high school entries
    if cv.lang == "en":
        leaked = [term for term in HIGH_SCHOOL_TERMS if term in text_norm]
        report.add("No high school on EN profile", not leaked, f"found={leaked}" if leaked else "")

    return report
