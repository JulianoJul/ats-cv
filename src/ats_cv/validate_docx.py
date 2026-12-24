"""ATS structural and content validation for generated DOCX files."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.oxml.ns import qn

from ats_cv.models import ResolvedCV
from ats_cv.validate_pdf import HIGH_SCHOOL_TERMS, ValidationReport


def _extract_docx_all_text(doc: DocxDocument) -> str:
    """Extract all visible text runs (including hyperlinks) in document order."""
    lines: list[str] = []
    for paragraph in doc.paragraphs:
        chunks = [el.text for el in paragraph._p.iter(qn("w:t")) if el.text]
        line = "".join(chunks).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _is_single_column(doc: DocxDocument) -> bool:
    for section in doc.sections:
        sect_pr = section._sectPr
        cols = sect_pr.find(qn("w:cols"))
        if cols is not None:
            num = cols.get(qn("w:num"))
            if num is not None and num != "1":
                return False
    return True


def _is_us_letter(doc: DocxDocument) -> bool:
    for section in doc.sections:
        if section.page_width is None or section.page_height is None:
            return False
        width_in = section.page_width.inches
        height_in = section.page_height.inches
        if abs(width_in - 8.5) > 0.05 or abs(height_in - 11.0) > 0.05:
            return False
    return True


def validate_docx(docx_path: Path, cv: ResolvedCV) -> ValidationReport:
    """Validate single-column structure, zero tables/images/textboxes, and ATS content."""
    report = ValidationReport(target=f"DOCX ({docx_path.name})")

    exists = docx_path.exists() and docx_path.stat().st_size > 0
    report.add("DOCX generated", exists, str(docx_path))
    if not exists:
        return report

    doc = Document(str(docx_path))
    body_xml = doc.element.body.xml

    report.add("Single-column document", _is_single_column(doc), "")
    report.add("US Letter page size", _is_us_letter(doc), "8.5 x 11 in")
    report.add("No tables", len(doc.tables) == 0, f"tables={len(doc.tables)}")

    has_images = (
        len(doc.inline_shapes) > 0
        or "<w:drawing" in body_xml
        or "<w:pict" in body_xml
        or "<v:shape" in body_xml
    )
    report.add("No images or floating shapes", not has_images, "")

    has_textboxes = "<w:txbxContent" in body_xml or "txbxContent" in body_xml
    report.add("No text boxes", not has_textboxes, "")

    hyperlink_count = len(list(doc.element.body.iter(qn("w:hyperlink"))))
    expected_links = 1 + len(cv.personal.links)  # mailto + web links
    report.add(
        "Clickable hyperlinks present",
        hyperlink_count >= expected_links,
        f"hyperlinks={hyperlink_count}",
    )

    text = _extract_docx_all_text(doc)
    text_norm = " ".join(text.lower().split())

    contact_items = [
        cv.personal.name,
        str(cv.personal.email),
        cv.personal.phone,
        cv.personal.location,
        *cv.languages,
        cv.availability,
    ]
    for link in cv.personal.links:
        contact_items.append(link.display)

    missing_contact = [item for item in contact_items if item.lower() not in text_norm]
    report.add(
        "Contact & metadata present",
        not missing_contact,
        f"missing={missing_contact}" if missing_contact else f"{len(contact_items)} items",
    )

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
        "Standard section names found",
        not missing_headings,
        f"missing={missing_headings}" if missing_headings else f"{len(expected_headings)} sections",
    )
    in_order = len(positions) == len(expected_headings) and positions == sorted(positions)
    report.add("Linear section order preserved", in_order, "")

    if cv.lang == "en":
        leaked = [term for term in HIGH_SCHOOL_TERMS if term in text_norm]
        report.add("No high school on EN profile", not leaked, f"found={leaked}" if leaked else "")

    return report
