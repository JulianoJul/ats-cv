# ats-cv

[![CI](https://github.com/JulianoJul/ats-cv/actions/workflows/ci.yml/badge.svg)](https://github.com/JulianoJul/ats-cv/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Typst + python-docx](https://img.shields.io/badge/Renderers-Typst%20%2B%20python--docx-0F766E)
![Pydantic v2](https://img.shields.io/badge/Validation-Pydantic%20v2-E92063)
[![MIT License](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Single-source, versionable ATS resume compiler that turns one canonical YAML file and role profile overlays into verified 1-page US Letter PDFs and single-column DOCX files.**

`ats-cv` validates your career data once with Pydantic v2, builds native PDF (`Jinja2` + `Typst`) and DOCX (`python-docx`) outputs in parallel without lossy format conversion, and verifies every generated document against strict Poppler and OOXML ATS rules.

[Portfolio](https://portfolio.julianocardona.workers.dev) · [DECISIONS.md](./DECISIONS.md) · [AGENTS.md](./AGENTS.md) · [LICENSE](./LICENSE)

> [!NOTE]
> All previews, terminal outputs, and tracked fixtures in this repository use 100% synthetic sample data (`Alex Rivera` in `data/cv.example.yaml` and `data/profiles.example/`). Personal `data/cv.yaml` and `data/profiles/` remain gitignored and strictly local.

<p align="center">
  <img src="docs/media/showcase-hero.png" alt="ats-cv generated 1-page ATS resumes across Applied AI, Software Engineering, and Data Analyst profiles" width="960">
</p>

## Automated ATS Verification & Sample Outputs

Every build can be checked end-to-end with `uv run cv check --all`, running Poppler (`pdfinfo`, `pdffonts`, `pdftotext`) and OOXML structural assertions across all configured profiles:

<p align="center">
  <img src="docs/media/cli-validation.svg" alt="Real ats-cv CLI validation output passing Poppler and OOXML checks across all 4 synthetic profiles" width="820">
</p>

Full-page synthetic previews rendered directly from `data/cv.example.yaml` and `data/profiles.example/`:

| Applied AI & Automation (`applied-ai-en`) | Software Engineer (`software-eng-en`) |
| :---: | :---: |
| ![Applied AI sample resume](docs/media/sample-applied-ai-en.png) | ![Software Engineer sample resume](docs/media/sample-software-eng-en.png) |

| Data Analyst (`data-analyst-en`) | Data Entry (`data-entry-en`) |
| :---: | :---: |
| ![Data Analyst sample resume](docs/media/sample-data-analyst-en.png) | ![Data Entry sample resume](docs/media/sample-data-entry-en.png) |

## Architecture

```mermaid
flowchart LR
  Inputs["YAML Inputs: data/cv.yaml (or cv.example.yaml) + profiles/*.yaml (or profiles.example/*.yaml)"]
  Model["Pydantic v2 Validation (ResolvedCV)"]
  Typst["Jinja2 -> Typst Renderer"]
  Docx["python-docx Renderer"]
  PdfOut["dist/*.pdf (1-page US Letter)"]
  DocxOut["dist/*.docx (single-column OOXML)"]
  Poppler["Poppler Checks (pdfinfo, pdffonts, pdftotext)"]
  Ooxml["OOXML Checks (1-column, 0 tables/images/textboxes)"]
  Gate["uv run cv check --all"]

  Inputs --> Model
  Model --> Typst
  Model --> Docx
  Typst --> PdfOut
  Docx --> DocxOut
  PdfOut --> Poppler
  DocxOut --> Ooxml
  Poppler --> Gate
  Ooxml --> Gate
```

## Highlights

- **Single Source of Truth**: Maintain contact info, experience bullets, projects, skills, and education once in YAML and derive role-specific resumes via lightweight profile overlays.
- **Dual Native Renderers**: Generate PDF via Jinja2 + Typst and DOCX via `python-docx` from the same validated `ResolvedCV` model instead of lossy cross-format conversion.
- **Strict ATS Validation**: Enforces 1-page US Letter dimensions (`612 x 792 pts` / `8.5 x 11 in`), single-column layout, zero tables/images/textboxes in DOCX, embedded PDF fonts, clean Unicode `•` bullets (no Symbol/PUA glyphs), clickable visible hyperlinks, and linear reading order.
- **Clean Personal vs. Sample Separation**: Public synthetic fixtures live in `data/cv.example.yaml` and `data/profiles.example/`; personal `data/cv.yaml` and `data/profiles/` are gitignored and never leaked.
- **Zero TeX Install**: Compiles PDFs deterministically using the Python `typst` wheel and system `Liberation Sans` (with optional headless LibreOffice fallback).
- **Tokenize-Based Dual Comment Mode**: Includes `scripts/comment_mode.py` built on Python's stdlib `tokenize` module for byte-for-byte lossless human/stripped comment switching verified in CI.

## Sample Profiles

| Profile ID | Target Track | Output Files (with `data/cv.example.yaml`) |
| --- | --- | --- |
| `data-entry-en` | Data Entry & Data Operations | `dist/Alex_Rivera_Data_Entry_EN.{pdf,docx}` |
| `data-analyst-en` | Data Analyst & Automation | `dist/Alex_Rivera_Data_Analyst_EN.{pdf,docx}` |
| `applied-ai-en` | Applied AI & Workflow Automation | `dist/Alex_Rivera_Applied_AI_EN.{pdf,docx}` |
| `software-eng-en` | Software Engineering (Go/Python/TS) | `dist/Alex_Rivera_Software_Engineer_EN.{pdf,docx}` |

## Quick Start

### Prerequisites

- [uv](https://docs.astral.sh/uv/) (manages Python `>= 3.11` and project dependencies)
- **Poppler CLI tools** (`pdftotext`, `pdfinfo`, `pdffonts`) for PDF ATS validation
- **Liberation Sans** font family for deterministic PDF typography

```bash
# Ubuntu / Debian
sudo apt-get update && sudo apt-get install -y poppler-utils fonts-liberation

# Arch / EndeavourOS
sudo pacman -S poppler ttf-liberation
```

### Install

```bash
uv sync
```

### Try the Synthetic Sample

When `data/cv.yaml` is absent, the CLI automatically falls back to `data/cv.example.yaml` and `data/profiles.example/` (or pass `--data data/cv.example.yaml` explicitly):

```bash
uv run cv build --all --data data/cv.example.yaml
uv run cv check --all --data data/cv.example.yaml
```

### Personalize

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

## Development, Comment Mode & Verification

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

## License

MIT License. Copyright (c) 2026 Juliano Cardona. See [LICENSE](./LICENSE) for details.
