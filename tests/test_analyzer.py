"""Tests for VeriTask analyzer and sandbox."""

from __future__ import annotations

from pathlib import Path

from veritask.analyzer import analyze_codebase
from veritask.sandbox import Sandbox

SHOPLITE_DIR = Path("targets/shoplite")


def test_analyzer_finds_shoplite_symbols_and_tests() -> None:
    profile = analyze_codebase(SHOPLITE_DIR)
    assert "OrderService" in profile.all_classes
    assert "checkout" in profile.extension_points.get("OrderService", [])
    assert profile.num_tests >= 30
    assert len(profile.test_node_ids) == profile.num_tests
    assert len(profile.base_hash) == 64


def test_analyzer_base_hash_is_stable() -> None:
    p1 = analyze_codebase(SHOPLITE_DIR)
    p2 = analyze_codebase(SHOPLITE_DIR)
    assert p1.base_hash == p2.base_hash
    assert p1.test_node_ids == p2.test_node_ids


def test_sandbox_runs_shoplite_baseline_tests() -> None:
    sbx = Sandbox(SHOPLITE_DIR)
    outcome = sbx.run_pytest(seed=42)
    assert outcome.returncode == 0
    assert not outcome.timed_out
    assert len(outcome.outcomes) >= 30
    assert all(status == "passed" for status in outcome.outcomes.values())
