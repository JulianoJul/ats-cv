"""Direct single-column ATS-friendly DOCX renderer using python-docx."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from ats_cv.models import ResolvedCV

FONT_NAME = "Liberation Sans"
NAVY_HEX = "1E3A5F"
INK_RGB = RGBColor(0x1F, 0x29, 0x33)
NAVY_RGB = RGBColor(0x1E, 0x3A, 0x5F)
MUTED_RGB = RGBColor(0x4A, 0x55, 0x68)
SEP_RGB = RGBColor(0x94, 0xA3, 0xB8)

PAGE_WIDTH_IN = 8.5
PAGE_HEIGHT_IN = 11.0
MARGIN_TOP_IN = 0.46
MARGIN_BOTTOM_IN = 0.44
MARGIN_LEFT_IN = 0.56
MARGIN_RIGHT_IN = 0.56
CONTENT_WIDTH_IN = PAGE_WIDTH_IN - MARGIN_LEFT_IN - MARGIN_RIGHT_IN
BODY_PT = 9.15


def _set_run_font_family(run_element: Any, font_name: str = FONT_NAME) -> None:
    # Word requires ascii, hAnsi, and cs font attributes to avoid falling back to Calibri.
    r_pr = run_element.find(qn("w:rPr"))
    if r_pr is None:
        r_pr = OxmlElement("w:rPr")
        run_element.insert(0, r_pr)
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    r_fonts.set(qn("w:ascii"), font_name)
    r_fonts.set(qn("w:hAnsi"), font_name)
    r_fonts.set(qn("w:cs"), font_name)


def _configure_style(
    doc: DocxDocument,
    style_name: str,
    size_pt: float,
    color: RGBColor = INK_RGB,
    bold: bool = False,
    space_before: float = 0.0,
    space_after: float = 0.0,
) -> None:
    style = doc.styles[style_name]
    style.font.name = FONT_NAME
    style.font.size = Pt(size_pt)
    style.font.bold = bold
    style.font.color.rgb = color
    style.paragraph_format.space_before = Pt(space_before)
    style.paragraph_format.space_after = Pt(space_after)
    style.paragraph_format.line_spacing = 1.05
    _set_run_font_family(style._element, FONT_NAME)


def _add_styled_run(
    paragraph: Any,
    text: str,
    size_pt: float = BODY_PT,
    bold: bool = False,
    color: RGBColor = INK_RGB,
) -> Any:
    run = paragraph.add_run(text)
    run.font.name = FONT_NAME
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = color
    _set_run_font_family(run._r, FONT_NAME)
    return run


def _add_hyperlink(
    paragraph: Any,
    text: str,
    url: str,
    size_pt: float = 8.9,
    color_hex: str = NAVY_HEX,
) -> None:
    """Append an external clickable OOXML hyperlink with visible text."""
    r_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    run_el = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")

    r_fonts = OxmlElement("w:rFonts")
    r_fonts.set(qn("w:ascii"), FONT_NAME)
    r_fonts.set(qn("w:hAnsi"), FONT_NAME)
    r_fonts.set(qn("w:cs"), FONT_NAME)
    r_pr.append(r_fonts)

    color = OxmlElement("w:color")
    color.set(qn("w:val"), color_hex)
    r_pr.append(color)

    half_points = str(int(round(size_pt * 2)))
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), half_points)
    r_pr.append(sz)
    sz_cs = OxmlElement("w:szCs")
    sz_cs.set(qn("w:val"), half_points)
    r_pr.append(sz_cs)

    run_el.append(r_pr)
    t_el = OxmlElement("w:t")
    t_el.text = text
    run_el.append(t_el)
    hyperlink.append(run_el)
    paragraph._p.append(hyperlink)


def _add_bottom_border(paragraph: Any, color_hex: str = NAVY_HEX, size: str = "6") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "3")
    bottom.set(qn("w:color"), color_hex)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def _add_section_heading(doc: DocxDocument, title: str) -> None:
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(6.0)
    p.paragraph_format.space_after = Pt(2.8)
    p.paragraph_format.keep_with_next = True
    _add_styled_run(p, title.upper(), size_pt=9.6, bold=True, color=NAVY_RGB)
    _add_bottom_border(p)


def _add_right_tab_line(
    doc: DocxDocument,
    left_text: str,
    right_text: str,
    left_bold: bool = True,
    right_bold: bool = False,
    right_size: float = 9.0,
    space_before: float = 0.0,
    space_after: float = 1.5,
    keep_with_next: bool = True,
) -> None:
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = keep_with_next
    p.paragraph_format.tab_stops.add_tab_stop(
        Inches(CONTENT_WIDTH_IN),
        alignment=WD_TAB_ALIGNMENT.RIGHT,
    )
    _add_styled_run(p, left_text, size_pt=BODY_PT, bold=left_bold, color=INK_RGB)
    _add_styled_run(p, "\t", size_pt=right_size, bold=False, color=MUTED_RGB)
    _add_styled_run(p, right_text, size_pt=right_size, bold=right_bold, color=MUTED_RGB)


def _add_bullet(doc: DocxDocument, text: str) -> None:
    """Add a clean single-column hanging-indent Unicode bullet paragraph."""
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.left_indent = Inches(0.22)
    p.paragraph_format.first_line_indent = Inches(-0.12)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(1.5)
    _add_styled_run(p, "• ", size_pt=BODY_PT, bold=False, color=INK_RGB)
    _add_styled_run(p, text, size_pt=BODY_PT, bold=False, color=INK_RGB)


def render_docx(cv: ResolvedCV, output_path: Path) -> Path:
    """Build a linear, single-column ATS DOCX directly from ResolvedCV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()

    doc.core_properties.title = f"{cv.personal.name} - {cv.personal.title}"
    doc.core_properties.author = cv.personal.name

    section = doc.sections[0]
    section.page_width = Inches(PAGE_WIDTH_IN)
    section.page_height = Inches(PAGE_HEIGHT_IN)
    section.top_margin = Inches(MARGIN_TOP_IN)
    section.bottom_margin = Inches(MARGIN_BOTTOM_IN)
    section.left_margin = Inches(MARGIN_LEFT_IN)
    section.right_margin = Inches(MARGIN_RIGHT_IN)
    section.header_distance = Inches(0.2)
    section.footer_distance = Inches(0.2)

    _configure_style(doc, "Normal", size_pt=BODY_PT, color=INK_RGB, space_after=2.0)
    _configure_style(doc, "Heading 1", size_pt=10.0, color=NAVY_RGB, bold=True)

    # Name
    name_size = 16.0 if len(cv.personal.name) > 26 else 17.0
    p_name = doc.add_paragraph(style="Normal")
    p_name.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_name.paragraph_format.space_after = Pt(2.0)
    _add_styled_run(p_name, cv.personal.name, size_pt=name_size, bold=True, color=NAVY_RGB)

    # Target Job Title
    p_title = doc.add_paragraph(style="Normal")
    p_title.paragraph_format.space_after = Pt(2.5)
    _add_styled_run(p_title, cv.personal.title, size_pt=10.6, bold=True, color=INK_RGB)

    # Contact line 1: Location | Phone | Email
    p_contact1 = doc.add_paragraph(style="Normal")
    p_contact1.paragraph_format.space_after = Pt(1.5)
    _add_styled_run(p_contact1, cv.personal.location, size_pt=8.9, color=MUTED_RGB)
    _add_styled_run(p_contact1, " | ", size_pt=8.9, color=SEP_RGB)
    _add_styled_run(p_contact1, cv.personal.phone, size_pt=8.9, color=MUTED_RGB)
    _add_styled_run(p_contact1, " | ", size_pt=8.9, color=SEP_RGB)
    _add_hyperlink(p_contact1, str(cv.personal.email), f"mailto:{cv.personal.email}", size_pt=8.9)

    # Contact line 2: LinkedIn | GitHub | Portfolio
    if cv.personal.links:
        p_contact2 = doc.add_paragraph(style="Normal")
        p_contact2.paragraph_format.space_after = Pt(2.5)
        for idx, link in enumerate(cv.personal.links):
            if idx > 0:
                _add_styled_run(p_contact2, " | ", size_pt=8.9, color=SEP_RGB)
            _add_hyperlink(p_contact2, link.display, link.url, size_pt=8.9)

    # Professional Summary
    _add_section_heading(doc, cv.section_headings.summary)
    p_summary = doc.add_paragraph(style="Normal")
    p_summary.paragraph_format.space_after = Pt(2.0)
    _add_styled_run(p_summary, cv.summary, size_pt=BODY_PT, color=INK_RGB)

    # Skills
    _add_section_heading(doc, cv.section_headings.skills)
    for idx, group in enumerate(cv.skills):
        p_skill = doc.add_paragraph(style="Normal")
        p_skill.paragraph_format.space_after = Pt(2.5 if idx < len(cv.skills) - 1 else 2.0)
        _add_styled_run(p_skill, f"{group.label}: ", size_pt=BODY_PT, bold=True, color=INK_RGB)
        _add_styled_run(p_skill, ", ".join(group.items), size_pt=BODY_PT, color=INK_RGB)

    # Professional Experience
    _add_section_heading(doc, cv.section_headings.experience)
    for exp_idx, item in enumerate(cv.experience):
        _add_right_tab_line(
            doc,
            left_text=item.role,
            right_text=f"{item.start} – {item.end}",
            left_bold=True,
            right_bold=True,
            right_size=9.1,
            space_before=3.0 if exp_idx > 0 else 0.0,
            space_after=1.5,
            keep_with_next=True,
        )
        p_org = doc.add_paragraph(style="Normal")
        p_org.paragraph_format.space_after = Pt(3.0)
        p_org.paragraph_format.keep_with_next = True
        _add_styled_run(p_org, item.company, size_pt=9.2, bold=True, color=MUTED_RGB)
        _add_styled_run(p_org, " | ", size_pt=9.0, color=SEP_RGB)
        _add_styled_run(p_org, item.location, size_pt=9.0, color=MUTED_RGB)
        for bullet in item.bullets:
            _add_bullet(doc, bullet)

    # Projects
    if cv.projects:
        _add_section_heading(doc, cv.section_headings.projects)
        for proj_idx, proj in enumerate(cv.projects):
            p_proj = doc.add_paragraph(style="Normal")
            p_proj.paragraph_format.space_before = Pt(4.5 if proj_idx > 0 else 0.0)
            p_proj.paragraph_format.space_after = Pt(1.2)
            p_proj.paragraph_format.keep_with_next = True
            _add_styled_run(p_proj, proj.name, size_pt=BODY_PT, bold=True, color=INK_RGB)

            if proj.technologies:
                p_tech = doc.add_paragraph(style="Normal")
                p_tech.paragraph_format.space_after = Pt(2.8)
                p_tech.paragraph_format.keep_with_next = True
                _add_styled_run(
                    p_tech,
                    " · ".join(proj.technologies),
                    size_pt=8.8,
                    color=MUTED_RGB,
                )

            for bullet in proj.bullets:
                _add_bullet(doc, bullet)

    # Education
    _add_section_heading(doc, cv.section_headings.education)
    for edu_idx, edu in enumerate(cv.education):
        _add_right_tab_line(
            doc,
            left_text=edu.degree,
            right_text=edu.period,
            left_bold=True,
            right_bold=False,
            right_size=9.0,
            space_before=4.0 if edu_idx > 0 else 0.0,
            space_after=1.2,
            keep_with_next=True,
        )
        p_inst = doc.add_paragraph(style="Normal")
        p_inst.paragraph_format.space_after = Pt(1.5 if edu_idx < len(cv.education) - 1 else 2.0)
        _add_styled_run(
            p_inst,
            f"{edu.institution} | {edu.details}",
            size_pt=9.0,
            color=MUTED_RGB,
        )

    # Languages & Availability (and optional Competencies)
    _add_section_heading(doc, cv.section_headings.additional)
    p_lang = doc.add_paragraph(style="Normal")
    p_lang.paragraph_format.space_after = Pt(2.5)
    _add_styled_run(
        p_lang,
        f"{cv.additional_labels.languages}: ",
        size_pt=BODY_PT,
        bold=True,
        color=INK_RGB,
    )
    _add_styled_run(p_lang, " | ".join(cv.languages), size_pt=BODY_PT, color=INK_RGB)

    p_avail = doc.add_paragraph(style="Normal")
    p_avail.paragraph_format.space_after = Pt(2.5 if cv.competencies else 0.0)
    _add_styled_run(
        p_avail,
        f"{cv.additional_labels.availability}: ",
        size_pt=BODY_PT,
        bold=True,
        color=INK_RGB,
    )
    _add_styled_run(p_avail, cv.availability, size_pt=BODY_PT, color=INK_RGB)

    if cv.competencies:
        p_comp = doc.add_paragraph(style="Normal")
        p_comp.paragraph_format.space_after = Pt(0.0)
        _add_styled_run(
            p_comp,
            f"{cv.additional_labels.competencies}: ",
            size_pt=BODY_PT,
            bold=True,
            color=INK_RGB,
        )
        _add_styled_run(p_comp, cv.competencies, size_pt=BODY_PT, color=INK_RGB)

    doc.save(str(output_path))
    return output_path
