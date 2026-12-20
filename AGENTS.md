# Repository instructions

Read `README.md` and `pyproject.toml` before changing generator logic, models, or templates.

Keep Python ≥3.11, `uv`, Pydantic v2, Jinja2, Typst, `python-docx`, `pytest`, and `ruff`. Preserve `uv.lock`.

`data/cv.yaml` (or `data/cv.example.yaml` for public examples, plus overlays in `data/profiles/*.yaml`) is the single source of truth. Never fabricate experience, metrics, credentials, clients, or URLs; confirm new personal facts with the author.

Maintain strict ATS guarantees: 1-page US Letter PDF, single-column DOCX, embedded fonts, native Unicode bullets, linear reading order, and zero photos, tables, images, or textboxes.

After source, template, or data changes run `uv run cv build --all`, `uv run cv check --all`, `uv run pytest`, and `uv run ruff check .`. Prefer `rtk` (if installed) for verbose `git`, `pytest`, and `ruff` commands to reduce token usage.

Report testing limits candidly. Never suppress validation findings just to make a check pass, and never commit secrets or OAuth tokens.
