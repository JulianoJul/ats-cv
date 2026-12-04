# ats-cv

Single-source, versionable ATS resume generator that compiles one canonical YAML file (`data/cv.yaml`) and targeted role profiles (`data/profiles/*.yaml`) into **1-page US Letter PDFs** (Jinja2 + Typst) and **single-column ATS DOCX files** (`python-docx`), backed by automated Poppler and OOXML integrity checks.

## Architecture

```text
data/cv.yaml (or data/cv.example.yaml) + data/profiles/*.yaml
                             │
                             ▼
                Pydantic v2 Validation (ResolvedCV)
                       ┌─────┴─────┐
                       ▼           ▼
                 Jinja2 → Typst   python-docx
                       │           │
                       ▼           ▼
                  dist/*.pdf   dist/*.docx
                       │           │
                 Poppler checks   OOXML checks
                       └─────┬─────┘
                             ▼
                     uv run cv check --all
```

- **Single source of truth**: maintain personal details, experience bullets, projects, skills, and education once in YAML, and tailor multiple role/language variants via lightweight profile overlays.
- **Dual native renderers**: PDF and DOCX are built independently from the same validated `ResolvedCV` model rather than lossy cross-format conversion.
- **Zero TeX install required**: uses the Python `typst` wheel with system `Liberation Sans` (and optional headless LibreOffice fallback).
- **Automated ATS validation**: enforces 1-page US Letter dimensions (`612 x 792 pts` / `8.5 x 11 in`), single-column layout, zero tables/images/textboxes in DOCX, embedded PDF fonts, clean Unicode `•` bullets (no Symbol/PUA garbage glyphs), clickable visible hyperlinks, and strict linear reading order.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (manages Python `>= 3.11` and dependencies)
- **Poppler CLI tools** (`pdftotext`, `pdfinfo`, `pdffonts`) for PDF ATS validation
- **Liberation Sans** font family for deterministic PDF typography

```bash
# Ubuntu / Debian
sudo apt-get update && sudo apt-get install -y poppler-utils fonts-liberation

# Arch / EndeavourOS
sudo pacman -S poppler ttf-liberation
```

## Quick Start

1. **Install dependencies**

   ```bash
   uv sync
   ```

2. **Try it immediately with the included synthetic sample**

   When `data/cv.yaml` is not present, the CLI automatically falls back to `data/cv.example.yaml` (or pass `--data data/cv.example.yaml` explicitly):

   ```bash
   uv run cv build --all
   uv run cv check --all
   ```

3. **Personalize with your own CV data**

   `data/cv.yaml` is gitignored so your personal details stay local and never get committed:

   ```bash
   cp data/cv.example.yaml data/cv.yaml
   # Edit data/cv.yaml and tailor data/profiles/*.yaml (including output_name)
   uv run cv build --all && uv run cv check --all
   ```

## CLI Commands

```bash
# List all configured profiles and output targets
uv run cv list-profiles

# Build all profiles or a single profile (PDF + DOCX)
uv run cv build --all
uv run cv build data-entry-en
uv run cv build --all --data data/cv.example.yaml
uv run cv build data-analyst-en --pdf-only
uv run cv build data-analyst-en --docx-only

# Run full YAML/Pydantic, DOCX OOXML, and PDF Poppler ATS checks
uv run cv check --all
uv run cv check data-analyst-en

# Inspect plain-text PDF extraction (what ATS parsers actually read)
uv run cv extract data-entry-en
uv run cv extract data-entry-en --layout

# Remove intermediate .typ files from build/
uv run cv clean
```

## Sample Profiles

| Profile ID | Language | Output Files (with `data/cv.example.yaml`) |
| --- | --- | --- |
| `data-entry-en` | English | `dist/Alex_Rivera_Data_Entry_EN.{pdf,docx}` |
| `data-analyst-en` | English | `dist/Alex_Rivera_Data_Analyst_EN.{pdf,docx}` |
| `analista-datos-es` | Spanish | `dist/Alex_Rivera_Analista_Datos_ES.{pdf,docx}` |

## Development & Testing

```bash
uv run ruff check .
uv run pytest
```
