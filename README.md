# ats-cv

Single-source, versionable ATS resume generator that compiles one canonical YAML file (`data/cv.yaml`) and targeted role profiles (`data/profiles/*.yaml`) into **1-page US Letter PDFs** (Jinja2 + Typst) and **single-column ATS DOCX files** (`python-docx`), backed by automated Poppler and OOXML integrity checks.

## Architecture

```text
data/cv.yaml (or data/cv.example.yaml) + data/profiles/*.yaml (or data/profiles.example/*.yaml)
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

- **Single source of truth**: maintain personal details, experience bullets, projects, skills, and education once in YAML, and tailor multiple role variants via lightweight profile overlays.
- **Dual native renderers**: PDF and DOCX are built independently from the same validated `ResolvedCV` model rather than lossy cross-format conversion.
- **Clean personal vs. sample separation**: `data/cv.example.yaml` and `data/profiles.example/` are tracked synthetic fixtures; `data/cv.yaml` and `data/profiles/` are gitignored so personal data stays strictly local.
- **Zero TeX install required**: uses the Python `typst` wheel with system `Liberation Sans` (and optional headless LibreOffice fallback).
- **Automated ATS validation**: enforces 1-page US Letter dimensions (`612 x 792 pts` / `8.5 x 11 in`), single-column layout, zero tables/images/textboxes in DOCX, embedded PDF fonts, clean Unicode `•` bullets (no Symbol/PUA garbage glyphs), clickable visible hyperlinks, and strict linear reading order.

## Sample Visual Previews

Rendered directly from the tracked synthetic `data/cv.example.yaml` and `data/profiles.example/` fixtures:

| Applied AI & Automation (`applied-ai-en`) | Data Analyst (`data-analyst-en`) | Software Engineer (`software-eng-en`) |
| :---: | :---: | :---: |
| ![Applied AI sample resume](docs/media/sample-applied-ai-en.png) | ![Data Analyst sample resume](docs/media/sample-data-analyst-en.png) | ![Software Engineer sample resume](docs/media/sample-software-eng-en.png) |

## Sample Profiles

| Profile ID | Target Track | Output Files (with `data/cv.example.yaml`) |
| --- | --- | --- |
| `data-entry-en` | Data Entry & Data Operations | `dist/Alex_Rivera_Data_Entry_EN.{pdf,docx}` |
| `data-analyst-en` | Data Analyst & Automation | `dist/Alex_Rivera_Data_Analyst_EN.{pdf,docx}` |
| `applied-ai-en` | Applied AI & Workflow Automation | `dist/Alex_Rivera_Applied_AI_EN.{pdf,docx}` |
| `software-eng-en` | Software Engineering (Go/Python/TS) | `dist/Alex_Rivera_Software_Engineer_EN.{pdf,docx}` |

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

   When `data/cv.yaml` is absent, the CLI automatically falls back to `data/cv.example.yaml` and `data/profiles.example/` (or pass `--data data/cv.example.yaml` explicitly):

   ```bash
   uv run cv build --all --data data/cv.example.yaml
   uv run cv check --all --data data/cv.example.yaml
   ```

3. **Personalize with your own CV data**

   Both `data/cv.yaml` and `data/profiles/` are gitignored so personal details stay local:

   ```bash
   cp data/cv.example.yaml data/cv.yaml
   cp -r data/profiles.example data/profiles
   # Edit data/cv.yaml and tailor data/profiles/*.yaml (including output_name)
   uv run cv build --all && uv run cv check --all
   ```

## CLI Commands

```bash
# List configured profiles and output targets
uv run cv list-profiles
uv run cv list-profiles --data data/cv.example.yaml --profiles data/profiles.example

# Build all profiles or a single profile (PDF + DOCX)
uv run cv build --all
uv run cv build applied-ai-en
uv run cv build --all --data data/cv.example.yaml
uv run cv build data-analyst-en --profiles data/profiles.example --pdf-only
uv run cv build software-eng-en --docx-only

# Run full YAML/Pydantic, DOCX OOXML, and PDF Poppler ATS checks
uv run cv check --all
uv run cv check applied-ai-en --data data/cv.example.yaml

# Inspect plain-text PDF extraction (what ATS parsers actually read)
uv run cv extract data-entry-en --data data/cv.example.yaml
uv run cv extract data-analyst-en --layout --data data/cv.example.yaml

# Remove intermediate .typ files from build/
uv run cv clean
```

## Development, Comment Mode & CI

```bash
# Lint & strict typechecking
uv run ruff check .
uv run mypy src tests scripts

# Dual comment-mode tooling (tokenize-based, lossless human <-> stripped)
uv run python scripts/comment_mode.py status
uv run python scripts/comment_mode.py strip
uv run python scripts/comment_mode.py restore
uv run python scripts/comment_mode.py check

# Full test suite & synthetic end-to-end check
uv run pytest
uv run cv build --all --data data/cv.example.yaml && uv run cv check --all --data data/cv.example.yaml
```

See [DECISIONS.md](DECISIONS.md) for architecture decision records and [LICENSE](LICENSE) for MIT licensing.
