"""Difficulty scoring for generated tasks."""

from __future__ import annotations

from typing import Any

from veritask.models import Difficulty


def count_active_param_branches(template_id: str, params: dict[str, Any]) -> int:
    """Count non-default optional feature branches enabled by sampled params."""
    active = 0
    for key, val in params.items():
        if val is None or val is False or val == 0 or val == "none":
            continue
        if key in {"kind", "bug_id", "strategy_name", "inject_via", "match", "rounding"}:
            continue
        if isinstance(val, bool) and val is True:
            active += 1
        elif key in {"min_subtotal", "max_uses", "max_items", "rate_bp", "threshold", "window_minutes"}:
            active += 1
        elif key in {"tiers", "tier_basis", "tax_on", "exempt_category", "restock", "fire", "duplicates", "case_sensitive", "case"}:
            if val not in {"none", "ignore", "insensitive", "per_line", "subtotal", "2-tier"}:
                active += 1
    return active


def compute_difficulty(
    patch_text: str,
    num_requirements: int,
    num_f2p_tests: int,
    template_id: str,
    params: dict[str, Any],
) -> tuple[float, Difficulty]:
    """Compute numeric difficulty score and easy/medium/hard tier per Section 10.8."""
    solution_loc = 0
    files_touched: set[str] = set()
    for line in patch_text.replace("\r\n", "\n").splitlines():
        if line.startswith("+++ "):
            path = line[4:].strip()
            if path != "/dev/null":
                files_touched.add(path)
        elif line.startswith("+") and not line.startswith("+++"):
            if line[1:].strip():
                solution_loc += 1

    branches = count_active_param_branches(template_id, params)
    score = (
        0.04 * solution_loc
        + 0.5 * len(files_touched)
        + 0.4 * num_requirements
        + 0.15 * num_f2p_tests
        + 0.8 * branches
    )
    score = round(score, 2)

    if score < 5.0:
        tier = Difficulty.EASY
    elif score <= 9.0:
        tier = Difficulty.MEDIUM
    else:
        tier = Difficulty.HARD
    return score, tier
