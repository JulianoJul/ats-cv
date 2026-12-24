"""Tests for tokenize-based dual comment-mode stripping and restoration."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def _load_comment_mode_module() -> ModuleType:
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "comment_mode.py"
    spec = importlib.util.spec_from_file_location("comment_mode", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["comment_mode"] = module
    spec.loader.exec_module(module)
    return module


SAMPLE_SOURCE = '''#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Example Author
"""Module docstring with # hash inside."""

# Narrative standalone comment to strip.
def compute(value: int) -> int:
    # SAFETY: Must stay non-negative before indexing.
    # INVARIANT: Preserves caller contract.
    label = "color #1E3A5F is not a comment"  # inline narrative to strip
    multi = """
    line one # not a comment
    # also not a comment
    """
    keep_noqa = value + 1  # noqa: F841
    keep_type = value + 2  # type: ignore[operator]
    keep_pragma = value + 3  # pragma: no cover
    keep_fmt = value + 4  # fmt: skip
    keep_pyright = value + 5  # pyright: ignore
    return len(label) + len(multi) + keep_noqa + keep_type + keep_pragma + keep_fmt + keep_pyright
'''


def test_strip_and_restore_lossless_and_preserves_directives() -> None:
    cm = _load_comment_mode_module()
    stripped, record = cm.strip_source(SAMPLE_SOURCE)

    # Narrative comments are removed.
    assert "Narrative standalone comment to strip." not in stripped
    assert "inline narrative to strip" not in stripped

    # Shebang, license, directives, SAFETY/INVARIANT, and strings with # survive.
    assert stripped.startswith("#!/usr/bin/env python3\n")
    assert "# SPDX-License-Identifier: MIT" in stripped
    assert "# Copyright (c) 2026 Example Author" in stripped
    assert "# SAFETY: Must stay non-negative before indexing." in stripped
    assert "# INVARIANT: Preserves caller contract." in stripped
    assert "# noqa: F841" in stripped
    assert "# type: ignore[operator]" in stripped
    assert "# pragma: no cover" in stripped
    assert "# fmt: skip" in stripped
    assert "# pyright: ignore" in stripped
    assert '"color #1E3A5F is not a comment"' in stripped
    assert "# also not a comment" in stripped

    # Round-trip is 100% byte-for-byte lossless.
    restored = cm.restore_source(stripped, record)
    assert restored == SAMPLE_SOURCE


def test_strip_and_restore_idempotent_via_cli(tmp_path: Path) -> None:
    cm = _load_comment_mode_module()
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    target = src_dir / "demo.py"
    target.write_text(SAMPLE_SOURCE, encoding="utf-8")
    manifest = tmp_path / ".comments" / "manifest.json"

    assert cm.main(["strip", "--root", str(tmp_path), "--manifest", str(manifest)]) == 0
    stripped_once = target.read_text(encoding="utf-8")
    assert "Narrative standalone comment to strip." not in stripped_once

    # Running strip a second time is idempotent.
    assert cm.main(["strip", "--root", str(tmp_path), "--manifest", str(manifest)]) == 0
    assert target.read_text(encoding="utf-8") == stripped_once

    # Check fails while in stripped mode.
    assert cm.main(["check", "--root", str(tmp_path), "--manifest", str(manifest)]) == 1

    # Restore brings back exact original source and is idempotent.
    assert cm.main(["restore", "--root", str(tmp_path), "--manifest", str(manifest)]) == 0
    assert target.read_text(encoding="utf-8") == SAMPLE_SOURCE
    assert cm.main(["restore", "--root", str(tmp_path), "--manifest", str(manifest)]) == 0
    assert target.read_text(encoding="utf-8") == SAMPLE_SOURCE

    # Check passes in human mode.
    assert cm.main(["check", "--root", str(tmp_path), "--manifest", str(manifest)]) == 0
