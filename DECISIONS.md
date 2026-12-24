# Architecture Decisions

Concise records of the core architectural choices in `ats-cv`.

## ADR-001: Single-Source YAML + Profile Overlays

- **Context**: Tailoring resumes for multiple role tracks (Data Entry, Data Analyst, Applied AI, Software Engineering) causes copy-paste drift when maintained as separate documents.
- **Decision**: Store canonical facts once in `data/cv.yaml` (validated by Pydantic v2 `MasterCV`) and define lightweight role overlays (`ProfileConfig`) that select summaries, skill groups, experience bullet sets, projects, and education entries.
- **Consequences**: Zero factual divergence across role variants; broken references fail fast during `resolve_cv()`.

## ADR-002: Dual Native Renderers (Typst PDF + python-docx DOCX)

- **Context**: Converting DOCX to PDF or PDF to DOCX degrades typography, embeds non-standard bullet glyphs, or breaks linear reading order.
- **Decision**: Render PDF via Jinja2 -> Typst (`templates/ats.typ.j2` + Python `typst` wheel) and DOCX directly via `python-docx` from the same `ResolvedCV` model, keeping headless LibreOffice only as an emergency fallback.
- **Consequences**: Deterministic 1-page US Letter PDFs with zero TeX installation, and clean single-column OOXML DOCX files with zero tables, images, or textboxes.

## ADR-003: Tracked `data/profiles.example/` vs. Gitignored `data/profiles/`

- **Context**: Storing personal profile configs in the same tracked `data/profiles/` directory as public synthetic samples causes git collisions and accidental leaks of personal output names or titles.
- **Decision**: Track public synthetic profiles in `data/profiles.example/` alongside `data/cv.example.yaml`, and gitignore `data/profiles/` alongside `data/cv.yaml`. Pair example CV runs automatically with `data/profiles.example/`, while allowing explicit `--data` and `--profiles` overrides.
- **Consequences**: Clean separation between public repository fixtures and local personal data; CI and fresh clones work out of the box with zero personal data.

## ADR-004: Tokenize-Based Dual Comment Mode

- **Context**: Narrative comments help human maintainers understand non-obvious invariants, while stripped code can be useful for compact inspection without risking lossy regex edits.
- **Decision**: Provide `scripts/comment_mode.py` built on Python's stdlib `tokenize` module and `.comments/manifest.json`. Always preserve shebangs, license headers, linter/type directives, and `SAFETY:`/`INVARIANT:` markers, and enforce human mode plus lossless round-trip in CI.
- **Consequences**: Byte-for-byte lossless, idempotent `strip`/`restore` cycles without touching `#` inside string literals.

## ADR-005: Automated Poppler & OOXML ATS Validation Gates

- **Context**: Visual inspection alone misses subtle ATS failure modes such as 2-page overflow, unembedded fonts, Symbol/PUA bullet glyphs, floating shapes, or scrambled text extraction order.
- **Decision**: Gate builds with `uv run cv check --all`, running Poppler (`pdfinfo`, `pdffonts`, `pdftotext`) against PDFs and OOXML inspection against DOCX files.
- **Consequences**: Every profile build is objectively verified for 1-page US Letter dimensions, embedded fonts, clean Unicode `•` bullets, clickable hyperlinks, and linear section order.
