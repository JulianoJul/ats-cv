# Repository Instructions

Read `README.md`, `pyproject.toml`, and `DECISIONS.md` before changing generator logic, models, or templates.

## Repository Map

- `src/ats_cv/`: Core package (`paths.py`, `models.py`, `loader.py`, `merge.py`, `render_typst.py`, `compile_pdf.py`, `render_docx.py`, `validate_pdf.py`, `validate_docx.py`, `cli.py`).
- `templates/ats.typ.j2`: Typst Jinja2 template for 1-page US Letter PDFs.
- `data/cv.example.yaml` & `data/profiles.example/`: Tracked synthetic public sample data (4 English profiles).
- `data/cv.yaml` & `data/profiles/`: Gitignored local personal CV data and personal profiles.
- `scripts/comment_mode.py` & `.comments/manifest.json`: Tokenize-based dual comment-mode tool.
- `tests/`: Unit, renderer, validation, CLI, and comment-mode test suite.
- `docs/media/`: Visual PNG previews rendered strictly from synthetic `Alex_Rivera_*` PDFs.
- `build/` & `dist/`: Gitignored intermediate `.typ` and compiled `.pdf`/`.docx` outputs.

## Stack & Data Rules

- Keep Python >=3.11, `uv`, Pydantic v2, Jinja2, Typst, `python-docx`, `pytest`, `ruff`, and `mypy`. Preserve `uv.lock`.
- `data/cv.yaml` + `data/profiles/*.yaml` (or `data/cv.example.yaml` + `data/profiles.example/*.yaml` for public examples) are the single source of truth.
- Never commit personal `data/cv.yaml`, `data/profiles/`, `dist/`, `build/`, secrets, OAuth tokens, or personal PDF screenshots.
- Never fabricate experience, metrics, credentials, clients, or URLs; confirm new personal facts with the author.

## Strict ATS Guarantees

- 1-page US Letter PDF (`612 x 792 pts` / `8.5 x 11 in`) with all fonts embedded (`Liberation Sans`).
- Single-column DOCX with zero photos, tables, images, floating shapes, or textboxes.
- Native Unicode `•` bullets (zero Symbol/PUA glyphs), clickable visible hyperlinks, and strict linear reading order.
- English profiles omit high school / secondary school entries.

## Verification Commands

Run after source, template, or data changes:

```bash
uv run ruff check .
uv run mypy src tests scripts
uv run python scripts/comment_mode.py check
uv run pytest
uv run cv build --all --data data/cv.example.yaml
uv run cv check --all --data data/cv.example.yaml
```

For local personal builds (when `data/cv.yaml` and `data/profiles/` exist):

```bash
uv run cv build --all
uv run cv check --all
```

Dual comment-mode helper:

```bash
uv run python scripts/comment_mode.py {strip,restore,check,status}
```

Always leave the repository in human mode (`restore`) before committing. Never suppress validation findings just to make a check pass, and report testing limits candidly.
