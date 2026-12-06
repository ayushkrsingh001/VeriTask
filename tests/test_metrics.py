"""Tests for diversity and distance metric computations."""

from __future__ import annotations

from veritask.metrics import (
    compute_code_footprint_diversity,
    compute_jaccard_distance,
    compute_tfidf_similarity,
)


def test_tfidf_similarity_identical_vs_disjoint() -> None:
    mat_same, mean_same = compute_tfidf_similarity(
        ["Add discount codes to checkout", "Add discount codes to checkout"]
    )
    assert mean_same > 0.99
    assert mat_same[0][1] > 0.99

    mat_diff, mean_diff = compute_tfidf_similarity(
        [
            "Implement shopping cart pagination and sorting",
            "Fix inventory release off by one error",
        ]
    )
    assert mean_diff < 0.2
    assert mat_diff[0][0] == 1.0


def test_jaccard_distance_known_inputs() -> None:
    assert compute_jaccard_distance({"a.py", "b.py"}, {"a.py", "b.py"}) == 0.0
    assert compute_jaccard_distance({"a.py"}, {"b.py"}) == 1.0
    assert compute_jaccard_distance({"a.py", "b.py"}, {"b.py", "c.py"}) == round(1.0 - 1 / 3, 4)

    mean_dist = compute_code_footprint_diversity([{"a.py"}, {"b.py"}, {"c.py"}])
    assert mean_dist == 1.0
