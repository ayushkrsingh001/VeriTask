"""Tests for evaluation harness with noop and reference solvers."""

from __future__ import annotations

from pathlib import Path

from veritask.analyzer import analyze_codebase
from veritask.evaluator import evaluate_tasks
from veritask.materializer import materialize_task
from veritask.proposer import propose_tasks
from veritask.solvers import NoopSolver, ReferenceSolver

SHOPLITE_DIR = Path("targets/shoplite")


def test_noop_zero_percent_and_reference_hundred_percent(tmp_path: Path) -> None:
    profile = analyze_codebase(SHOPLITE_DIR)
    proposals = propose_tasks(profile, count=3, seed=42)
    task_dirs = [
        materialize_task(tmpl, params, SHOPLITE_DIR, profile, 42, tmp_path / "tasks")
        for tmpl, params in proposals
    ]

    noop_summary = evaluate_tasks(task_dirs, NoopSolver())
    ref_summary = evaluate_tasks(task_dirs, ReferenceSolver())

    assert noop_summary["resolved_count"] == 0
    assert noop_summary["resolved_rate"] == 0.0
    assert ref_summary["resolved_count"] == len(task_dirs)
    assert ref_summary["resolved_rate"] == 1.0
