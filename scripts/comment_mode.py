#!/usr/bin/env python3
"""Tokenize-based dual comment-mode tool (human vs. stripped) for src/ and tests/."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tokenize
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

PRESERVED_DIRECTIVES = (
    "noqa",
    "type: ignore",
    "pragma:",
    "fmt:",
    "pyright:",
    "mypy:",
    "ruff:",
)
PRESERVED_MARKERS = (
    "SAFETY:",
    "INVARIANT:",
    "SPDX-License-Identifier:",
    "Copyright",
    "Licensed under",
)
DEFAULT_TARGET_DIRS = ("src", "tests")
DEFAULT_MANIFEST_REL = Path(".comments/manifest.json")


@dataclass(frozen=True)
class CommentEntry:
    """Single stripped comment record enabling lossless line-exact restoration."""

    kind: Literal["standalone", "inline"]
    line: int
    text: str


@dataclass(frozen=True)
class FileCommentRecord:
    """Manifest entry for one Python file."""

    human_sha256: str
    stripped_sha256: str
    comments: list[CommentEntry]


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _split_eol(line: str) -> tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    return line, ""


def is_preserved_comment(comment_text: str, line_no: int, col: int) -> bool:
    """Return True if a comment token must never be stripped."""
    if line_no == 1 and col == 0 and comment_text.startswith("#!"):
        return True
    body = comment_text[1:].lstrip()
    body_lower = body.lower()
    if any(body_lower.startswith(directive) for directive in PRESERVED_DIRECTIVES):
        return True
    return any(body.startswith(marker) for marker in PRESERVED_MARKERS)


def strip_source(source: str) -> tuple[str, FileCommentRecord]:
    """Strip narrative comments using Python's tokenizer and return a lossless record."""
    lines = source.splitlines(keepends=True)
    standalone_lines: set[int] = set()
    inline_strips: dict[int, tuple[int, str]] = {}
    entries: list[CommentEntry] = []

    reader = io.StringIO(source).readline
    for tok in tokenize.generate_tokens(reader):
        if tok.type != tokenize.COMMENT:
            continue
        line_no, col = tok.start
        if is_preserved_comment(tok.string, line_no, col):
            continue

        raw_line = lines[line_no - 1]
        prefix = raw_line[:col]
        if prefix.strip() == "":
            standalone_lines.add(line_no)
            entries.append(CommentEntry(kind="standalone", line=line_no, text=raw_line))
        else:
            trimmed_prefix = prefix.rstrip(" \t")
            ws_before = prefix[len(trimmed_prefix) :]
            suffix = ws_before + tok.string
            inline_strips[line_no] = (len(trimmed_prefix), suffix)
            entries.append(CommentEntry(kind="inline", line=line_no, text=suffix))

    new_lines: list[str] = []
    for idx, raw_line in enumerate(lines, start=1):
        if idx in standalone_lines:
            continue
        if idx in inline_strips:
            cut_at, _ = inline_strips[idx]
            _, eol = _split_eol(raw_line)
            new_lines.append(raw_line[:cut_at] + eol)
        else:
            new_lines.append(raw_line)

    stripped = "".join(new_lines)
    record = FileCommentRecord(
        human_sha256=_sha256(source),
        stripped_sha256=_sha256(stripped),
        comments=entries,
    )
    return stripped, record


def restore_source(stripped: str, record: FileCommentRecord) -> str:
    """Reconstruct exact human-mode source from stripped text and its FileCommentRecord."""
    current_hash = _sha256(stripped)
    if current_hash == record.human_sha256:
        return stripped
    if not record.comments:
        return stripped

    lines = stripped.splitlines(keepends=True)
    # INVARIANT: Re-insert standalone lines in ascending original line order before inline suffixes
    # so 1-indexed line numbers match the original file layout.
    for entry in sorted(
        (c for c in record.comments if c.kind == "standalone"),
        key=lambda c: c.line,
    ):
        lines.insert(entry.line - 1, entry.text)

    for entry in (c for c in record.comments if c.kind == "inline"):
        body, eol = _split_eol(lines[entry.line - 1])
        lines[entry.line - 1] = body + entry.text + eol

    restored = "".join(lines)
    if _sha256(restored) != record.human_sha256:
        raise ValueError("Restored content hash does not match recorded human_sha256")
    return restored


def iter_python_files(root: Path, target_dirs: tuple[str, ...] = DEFAULT_TARGET_DIRS) -> list[Path]:
    """Return sorted Python source files under the configured target directories."""
    files: list[Path] = []
    for rel_dir in target_dirs:
        base = root / rel_dir
        if base.exists():
            files.extend(sorted(base.rglob("*.py")))
    return files


def load_manifest(manifest_path: Path) -> tuple[str, dict[str, FileCommentRecord]]:
    """Load mode and per-file comment records from manifest JSON."""
    if not manifest_path.exists():
        return "human", {}
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    mode = str(raw.get("mode", "human"))
    records: dict[str, FileCommentRecord] = {}
    for rel_path, payload in raw.get("files", {}).items():
        comments = [
            CommentEntry(kind=item["kind"], line=int(item["line"]), text=str(item["text"]))
            for item in payload.get("comments", [])
        ]
        records[rel_path] = FileCommentRecord(
            human_sha256=str(payload["human_sha256"]),
            stripped_sha256=str(payload["stripped_sha256"]),
            comments=comments,
        )
    return mode, records


def save_manifest(
    manifest_path: Path,
    mode: Literal["human", "stripped"],
    records: dict[str, FileCommentRecord],
) -> None:
    """Persist manifest JSON deterministically."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "mode": mode,
        "files": {
            rel_path: {
                "human_sha256": rec.human_sha256,
                "stripped_sha256": rec.stripped_sha256,
                "comments": [asdict(c) for c in rec.comments],
            }
            for rel_path, rec in sorted(records.items())
        },
    }
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    manifest_path.write_text(serialized, encoding="utf-8")


def cmd_strip(root: Path, manifest_path: Path) -> int:
    """Strip narrative comments across target directories and update manifest."""
    _, existing = load_manifest(manifest_path)
    updated: dict[str, FileCommentRecord] = {}
    stripped_count = 0

    for path in iter_python_files(root):
        rel = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        current_hash = _sha256(source)

        prev = existing.get(rel)
        if prev is not None and current_hash == prev.stripped_sha256:
            updated[rel] = prev
            continue

        stripped, record = strip_source(source)
        if record.comments:
            path.write_text(stripped, encoding="utf-8")
            updated[rel] = record
            stripped_count += len(record.comments)

    save_manifest(manifest_path, "stripped", updated)
    print(f"Stripped {stripped_count} narrative comment(s) across {len(updated)} file(s).")
    return 0


def cmd_restore(root: Path, manifest_path: Path) -> int:
    """Restore stripped narrative comments from manifest back into human mode."""
    _, records = load_manifest(manifest_path)
    restored_files = 0

    for rel, record in sorted(records.items()):
        path = root / rel
        if not path.exists():
            continue
        current = path.read_text(encoding="utf-8")
        if _sha256(current) == record.human_sha256:
            continue
        restored = restore_source(current, record)
        path.write_text(restored, encoding="utf-8")
        restored_files += 1

    save_manifest(manifest_path, "human", records)
    print(f"Restored {restored_files} file(s) to human mode.")
    return 0


def cmd_status(root: Path, manifest_path: Path) -> int:
    """Report current comment mode and tracked comment counts."""
    mode, records = load_manifest(manifest_path)
    stripped_now = 0
    for rel, rec in records.items():
        path = root / rel
        if path.exists():
            h = _sha256(path.read_text(encoding="utf-8"))
            if h == rec.stripped_sha256 and rec.stripped_sha256 != rec.human_sha256:
                stripped_now += 1
    total_comments = sum(len(r.comments) for r in records.values())
    print(
        f"mode={mode} tracked_files={len(records)} "
        f"stripped_files={stripped_now} tracked_comments={total_comments}"
    )
    return 0


def cmd_check(root: Path, manifest_path: Path) -> int:
    """Verify human mode and lossless, idempotent round-trip across all Python files."""
    mode, records = load_manifest(manifest_path)
    errors: list[str] = []

    if mode != "human":
        errors.append(f"Manifest mode is '{mode}', expected 'human'.")

    for rel, rec in records.items():
        path = root / rel
        if path.exists():
            current_hash = _sha256(path.read_text(encoding="utf-8"))
            if current_hash == rec.stripped_sha256 and rec.stripped_sha256 != rec.human_sha256:
                errors.append(f"{rel} is currently stripped; run restore before committing.")

    checked = 0
    for path in iter_python_files(root):
        rel = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        stripped, rec = strip_source(source)
        restored = restore_source(stripped, rec)
        if restored != source:
            errors.append(f"{rel}: restore(strip(code)) != code")
        stripped_again, _ = strip_source(stripped)
        if stripped_again != stripped:
            errors.append(f"{rel}: strip is not idempotent")
        restored_again = restore_source(restored, rec)
        if restored_again != restored:
            errors.append(f"{rel}: restore is not idempotent")
        checked += 1

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"OK: checked {checked} Python file(s); human mode and lossless round-trip verified.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dual comment-mode manager for ats-cv.")
    parser.add_argument(
        "action",
        choices=("strip", "restore", "check", "status"),
        help="Operation to perform.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Path to manifest JSON (defaults to <root>/.comments/manifest.json).",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    manifest_path = (
        args.manifest.resolve() if args.manifest is not None else root / DEFAULT_MANIFEST_REL
    )

    if args.action == "strip":
        return cmd_strip(root, manifest_path)
    if args.action == "restore":
        return cmd_restore(root, manifest_path)
    if args.action == "status":
        return cmd_status(root, manifest_path)
    return cmd_check(root, manifest_path)


if __name__ == "__main__":
    raise SystemExit(main())
