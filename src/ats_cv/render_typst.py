"""Jinja2 renderer producing Typst source files from ResolvedCV."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ats_cv.models import ResolvedCV
from ats_cv.paths import ProjectPaths


def typst_str(value: object) -> str:
    """Encode an arbitrary string as a safe Typst double-quoted string literal."""
    text = str(value)
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def render_typst_source(cv: ResolvedCV, paths: ProjectPaths | None = None) -> str:
    """Render the Typst document string for a resolved CV."""
    resolved_paths = paths or ProjectPaths.from_root()
    env = Environment(
        loader=FileSystemLoader(str(resolved_paths.templates_dir)),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["typst_str"] = typst_str
    template = env.get_template("ats.typ.j2")
    return template.render(cv=cv)


def write_typst_file(cv: ResolvedCV, output_path: Path, paths: ProjectPaths | None = None) -> Path:
    """Render and write a .typ source file to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    source = render_typst_source(cv, paths=paths)
    output_path.write_text(source, encoding="utf-8")
    return output_path
