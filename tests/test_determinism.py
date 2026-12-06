"""Tests for deterministic generation and repeatability."""

from __future__ import annotations

from pathlib import Path

from veritask.analyzer import analyze_codebase
from veritask.hashing import sha256_dir, sha256_file
from veritask.materializer import materialize_task
from veritask.proposer import propose_tasks

SHOPLITE_DIR = Path("targets/shoplite")


def test_same_seed_produces_identical_tasks_and_hashes(tmp_path: Path) -> None:
    profile = analyze_codebase(SHOPLITE_DIR)
    proposals_a = propose_tasks(profile, count=4, seed=42)
    proposals_b = propose_tasks(profile, count=4, seed=42)

    assert [t.id for t, _ in proposals_a] == [t.id for t, _ in proposals_b]
    assert [p for _, p in proposals_a] == [p for _, p in proposals_b]

    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"
    ids_a: list[str] = []
    ids_b: list[str] = []

    for (ta, pa), (tb, pb) in zip(proposals_a, proposals_b):
        tdir_a = materialize_task(ta, pa, SHOPLITE_DIR, profile, 42, dir_a)
        tdir_b = materialize_task(tb, pb, SHOPLITE_DIR, profile, 42, dir_b)
        ids_a.append(tdir_a.name)
        ids_b.append(tdir_b.name)
        assert sha256_file(tdir_a / "TASK.md") == sha256_file(tdir_b / "TASK.md")
        assert sha256_file(tdir_a / "reference.patch") == sha256_file(tdir_b / "reference.patch")
        assert sha256_dir(tdir_a / "hidden_tests", extensions=(".py",)) == sha256_dir(
            tdir_b / "hidden_tests", extensions=(".py",)
        )

    assert ids_a == ids_b


def test_different_seed_produces_different_tasks(tmp_path: Path) -> None:
    profile = analyze_codebase(SHOPLITE_DIR)
    proposals_42 = propose_tasks(profile, count=10, seed=42)
    proposals_99 = propose_tasks(profile, count=10, seed=99)

    ids_42 = {
        materialize_task(t, p, SHOPLITE_DIR, profile, 42, tmp_path / "s42").name
        for t, p in proposals_42
    }
    ids_99 = {
        materialize_task(t, p, SHOPLITE_DIR, profile, 99, tmp_path / "s99").name
        for t, p in proposals_99
    }
    diff_ratio = len(ids_99 - ids_42) / len(ids_99)
    assert diff_ratio > 0.8
