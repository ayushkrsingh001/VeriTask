"""Tests for AST mutation generator."""

from __future__ import annotations

import shutil
from pathlib import Path

from veritask.analyzer import analyze_codebase
from veritask.materializer import materialize_task
from veritask.mutation import generate_mutants
from veritask.patching import apply_unified_diff
from veritask.proposer import propose_tasks

SHOPLITE_DIR = Path("targets/shoplite")


def test_mutator_produces_valid_deterministic_mutants(tmp_path: Path) -> None:
    profile = analyze_codebase(SHOPLITE_DIR)
    proposals = propose_tasks(profile, count=3, seed=42)
    dc_pair = next((t, p) for t, p in proposals if t.id == "discount_codes")
    task_dir = materialize_task(dc_pair[0], dc_pair[1], SHOPLITE_DIR, profile, 42, tmp_path / "t")

    solved = tmp_path / "solved"
    shutil.copytree(task_dir / "base_repo", solved)
    patch_text = (task_dir / "reference.patch").read_text(encoding="utf-8")
    apply_unified_diff(solved, patch_text)

    muts1 = generate_mutants(solved, patch_text, seed=42, max_mutants=12)
    muts2 = generate_mutants(solved, patch_text, seed=42, max_mutants=12)

    assert 1 <= len(muts1) <= 12
    assert [s for s, _ in muts1] == [s for s, _ in muts2]
    assert [c for _, c in muts1] == [c for _, c in muts2]

    for site, code in muts1:
        compile(code, site.rel_path, "exec")
