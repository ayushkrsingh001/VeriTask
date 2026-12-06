"""Diversity, reliability, repeatability, and validator self-test metrics."""

from __future__ import annotations

import difflib
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from veritask.analyzer import analyze_codebase
from veritask.hashing import canonical_json, sha256_dir, sha256_file
from veritask.materializer import materialize_task
from veritask.models import TaskSpec, ValidationReport
from veritask.proposer import propose_tasks
from veritask.specifier import render_requirements_and_contract
from veritask.templates.registry import load_templates
from veritask.validator import validate_task


def compute_tfidf_similarity(texts: list[str]) -> tuple[list[list[float]], float]:
    """Compute pairwise TF-IDF cosine similarity matrix and off-diagonal mean."""
    n = len(texts)
    if n == 0:
        return [], 0.0
    if n == 1:
        return [[1.0]], 0.0

    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf = vectorizer.fit_transform(texts)
        sim_mat = cosine_similarity(tfidf)
    except ValueError:
        return [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)], 0.0

    matrix = [[round(float(sim_mat[i, j]), 4) for j in range(n)] for i in range(n)]
    off_diag = [matrix[i][j] for i in range(n) for j in range(i + 1, n)]
    mean_sim = round(sum(off_diag) / len(off_diag), 4) if off_diag else 0.0
    return matrix, mean_sim


def compute_jaccard_distance(a: set[str], b: set[str]) -> float:
    """Compute Jaccard distance = 1 - |A ∩ B| / |A ∪ B| between two sets."""
    if not a and not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return round(1.0 - (len(a & b) / len(union)), 4)


def compute_code_footprint_diversity(file_sets: list[set[str]]) -> float:
    """Compute mean pairwise Jaccard distance across task file footprints."""
    n = len(file_sets)
    if n < 2:
        return 0.0
    dists = [
        compute_jaccard_distance(file_sets[i], file_sets[j])
        for i in range(n)
        for j in range(i + 1, n)
    ]
    return round(sum(dists) / len(dists), 4) if dists else 0.0


def _build_same_template_diff(specs: list[TaskSpec]) -> dict[str, Any]:
    """Compare two tasks from discount_codes (or first repeated template) side-by-side."""
    dc_specs = [s for s in specs if s.template_id == "discount_codes"]
    if len(dc_specs) >= 2:
        spec_a, spec_b = dc_specs[0], dc_specs[1]
    else:
        templates = {t.id: t for t in load_templates()}
        dc_tmpl = templates.get("discount_codes")
        if dc_specs and dc_tmpl is not None:
            spec_a = dc_specs[0]
            alt_params = {
                "kind": "fixed" if spec_a.params.get("kind") == "percent" else "percent",
                "value_percent": 20 if spec_a.params.get("kind") != "percent" else None,
                "value_fixed": 1000 if spec_a.params.get("kind") == "percent" else None,
                "min_subtotal": 5000 if spec_a.params.get("min_subtotal", 0) == 0 else 0,
                "max_uses": 1 if spec_a.params.get("max_uses") is None else None,
                "has_expiry": not bool(spec_a.params.get("has_expiry")),
                "case_sensitive": not bool(spec_a.params.get("case_sensitive")),
                "rounding": "half_up" if spec_a.params.get("kind") != "percent" else None,
            }
            reqs_b, _ = render_requirements_and_contract(dc_tmpl, alt_params)
            spec_b = spec_a.model_copy(
                update={
                    "task_id": "sample_variant",
                    "params": alt_params,
                    "requirements": reqs_b,
                }
            )
        elif len(specs) >= 2:
            spec_a, spec_b = specs[0], specs[1]
        else:
            return {"template_id": "none", "diff": ""}

    lines_a = [f"{r.id}: {r.text}" for r in spec_a.requirements]
    lines_b = [f"{r.id}: {r.text}" for r in spec_b.requirements]
    diff_text = "".join(
        difflib.unified_diff(
            [line + "\n" for line in lines_a],
            [line + "\n" for line in lines_b],
            fromfile=f"{spec_a.template_id} ({spec_a.task_id})",
            tofile=f"{spec_b.template_id} ({spec_b.task_id})",
        )
    )
    return {
        "template_id": spec_a.template_id,
        "task_a": {"task_id": spec_a.task_id, "params": spec_a.params, "requirements": lines_a},
        "task_b": {"task_id": spec_b.task_id, "params": spec_b.params, "requirements": lines_b},
        "diff": diff_text,
    }


def compute_diversity_metrics(task_dirs: list[Path]) -> dict[str, Any]:
    """Compute diversity metrics across a list of task directories."""
    specs: list[TaskSpec] = []
    texts: list[str] = []
    labels: list[str] = []

    for tdir in sorted(task_dirs):
        spec = TaskSpec.model_validate_json((tdir / "task.json").read_text(encoding="utf-8"))
        specs.append(spec)
        texts.append((tdir / "TASK.md").read_text(encoding="utf-8"))
        labels.append(f"{spec.task_id[:6]}({spec.template_id[:10]})")

    sim_matrix, mean_tfidf = compute_tfidf_similarity(texts)
    file_sets = [set(s.files_to_modify) for s in specs]
    mean_jaccard = compute_code_footprint_diversity(file_sets)

    param_keys = {(s.template_id, canonical_json(s.params)) for s in specs}
    param_uniqueness_pct = round(100.0 * len(param_keys) / len(specs), 2) if specs else 0.0

    template_counts = dict(sorted(Counter(s.template_id for s in specs).items()))
    category_counts = dict(sorted(Counter(s.category for s in specs).items()))
    type_counts = dict(sorted(Counter(s.task_type.value for s in specs).items()))
    difficulty_counts = {
        tier: sum(1 for s in specs if s.difficulty.value == tier)
        for tier in ("easy", "medium", "hard")
    }

    return {
        "total_tasks": len(specs),
        "unique_templates": len(template_counts),
        "unique_types": len(type_counts),
        "template_counts": template_counts,
        "category_counts": category_counts,
        "type_counts": type_counts,
        "difficulty_counts": difficulty_counts,
        "mean_tfidf_similarity": mean_tfidf,
        "similarity_matrix": sim_matrix,
        "task_labels": labels,
        "mean_jaccard_distance": mean_jaccard,
        "parameter_uniqueness_pct": param_uniqueness_pct,
        "same_template_diff": _build_same_template_diff(specs),
    }


def compute_reliability_metrics(
    accepted_dirs: list[Path],
    rejected_dirs: list[Path],
    eval_reports: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute validation gate pass rates, flake rate, mutation scores, and solver results."""
    all_reports: list[ValidationReport] = []
    accepted_reports: list[ValidationReport] = []
    rejected_reasons: list[dict[str, Any]] = []

    for tdir in sorted(accepted_dirs):
        rep_file = tdir / "validation_report.json"
        if rep_file.exists():
            rep = ValidationReport.model_validate_json(rep_file.read_text(encoding="utf-8"))
            all_reports.append(rep)
            accepted_reports.append(rep)

    for rdir in sorted(rejected_dirs):
        rep_file = rdir / "validation_report.json"
        if rep_file.exists():
            rep = ValidationReport.model_validate_json(rep_file.read_text(encoding="utf-8"))
            all_reports.append(rep)
            failed = [f"{g.gate}:{g.name}" for g in rep.gates if not g.passed]
            rejected_reasons.append({"task_id": rep.task_id, "failed_gates": failed})

    gate_stats: dict[str, dict[str, Any]] = {}
    for gate_id in ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"):
        matching = [g for rep in all_reports for g in rep.gates if g.gate == gate_id]
        passed_n = sum(1 for g in matching if g.passed)
        total_n = len(matching)
        gate_stats[gate_id] = {
            "name": matching[0].name if matching else gate_id,
            "passed": passed_n,
            "total": total_n,
            "pass_rate": round(passed_n / total_n, 4) if total_n else 0.0,
        }

    flake_rates = [rep.flake_rate for rep in accepted_reports]
    mean_flake_rate = round(sum(flake_rates) / len(flake_rates), 4) if flake_rates else 0.0

    mut_scores = [rep.mutation_score for rep in accepted_reports if rep.mutation_score is not None]
    mean_mutation_score = round(sum(mut_scores) / len(mut_scores), 4) if mut_scores else 0.0

    solver_summary: dict[str, dict[str, Any]] = {}
    for solver_name, data in sorted(eval_reports.items()):
        solver_summary[solver_name] = {
            "total": data.get("total", 0),
            "resolved_count": data.get("resolved_count", 0),
            "resolved_rate": data.get("resolved_rate", 0.0),
            "mean_score": data.get("mean_score", 0.0),
        }

    return {
        "accepted_count": len(accepted_dirs),
        "rejected_count": len(rejected_dirs),
        "rejected_reasons": rejected_reasons,
        "gate_stats": gate_stats,
        "mean_flake_rate": mean_flake_rate,
        "mean_mutation_score": mean_mutation_score,
        "solvers": solver_summary,
    }


def run_validator_self_test(sample_task_dir: Path) -> dict[str, Any]:
    """Run sabotage checks proving G6 catches weakened tests and G3 catches broken patches."""
    sample_task_dir = Path(sample_task_dir).resolve()
    tmp_root = Path(tempfile.mkdtemp(prefix="veritask_selftest_"))
    try:
        # Sabotage 1: weaken assertions & raises checks in hidden_tests -> G6 must fail
        weak_dir = tmp_root / "weak_tests_task"
        shutil.copytree(sample_task_dir, weak_dir)
        for test_file in sorted((weak_dir / "hidden_tests").glob("test_*.py")):
            lines = test_file.read_text(encoding="utf-8").splitlines()
            new_lines: list[str] = []
            in_raises_block = False
            raises_indent = ""
            for line in lines:
                stripped = line.lstrip()
                indent = line[: len(line) - len(stripped)]
                if in_raises_block and stripped and len(indent) <= len(raises_indent):
                    new_lines.append(f"{raises_indent}except Exception:")
                    new_lines.append(f"{raises_indent}    pass")
                    in_raises_block = False
                if stripped.startswith("with pytest.raises("):
                    new_lines.append(f"{indent}try:")
                    in_raises_block = True
                    raises_indent = indent
                elif stripped.startswith("assert "):
                    new_lines.append(f"{indent}assert True")
                else:
                    new_lines.append(line)
            if in_raises_block:
                new_lines.append(f"{raises_indent}except Exception:")
                new_lines.append(f"{raises_indent}    pass")
            with test_file.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write("\n".join(new_lines) + "\n")

        rep_weak = validate_task(weak_dir, flake_runs=1, run_mutation=True)
        g6_weak = next(g for g in rep_weak.gates if g.gate == "G6")

        # Sabotage 2: break reference.patch -> G3 must fail
        broken_dir = tmp_root / "broken_patch_task"
        shutil.copytree(sample_task_dir, broken_dir)
        patch_file = broken_dir / "reference.patch"
        patch_lines = patch_file.read_text(encoding="utf-8").splitlines()
        sabotaged_lines: list[str] = []
        changed = False
        for line in patch_lines:
            if line.startswith("+") and not line.startswith("+++") and re.search(r"\breturn\b", line):
                indent = line[1 : len(line) - len(line[1:].lstrip())]
                sabotaged_lines.append(f"+{indent}return None  # sabotaged")
                changed = True
            else:
                sabotaged_lines.append(line)
        if not changed:
            sabotaged_lines = []
        with patch_file.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(sabotaged_lines) + ("\n" if sabotaged_lines else ""))

        rep_broken = validate_task(broken_dir, flake_runs=1, run_mutation=False)
        g3_broken = next(g for g in rep_broken.gates if g.gate == "G3")

        return {
            "source_task_id": sample_task_dir.name,
            "weakened_tests_caught_by_g6": not g6_weak.passed,
            "weakened_tests_mutation_score": rep_weak.mutation_score,
            "weakened_tests_g6_details": g6_weak.details,
            "broken_patch_caught_by_g3": not g3_broken.passed,
            "broken_patch_g3_details": g3_broken.details,
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def _snapshot_hashes(tasks_root: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for tdir in sorted(p for p in tasks_root.iterdir() if p.is_dir() and (p / "task.json").exists()):
        spec = TaskSpec.model_validate_json((tdir / "task.json").read_text(encoding="utf-8"))
        rows.append(
            {
                "task_id": spec.task_id,
                "template_id": spec.template_id,
                "task_md_sha": sha256_file(tdir / "TASK.md"),
                "patch_sha": sha256_file(tdir / "reference.patch"),
                "hidden_tests_sha": sha256_dir(tdir / "hidden_tests", extensions=(".py",)),
            }
        )
    rows.sort(key=lambda r: r["task_id"])
    return rows


def run_repeatability_check(
    target_dir: Path,
    count: int,
    seed: int,
    other_seed: int | None = None,
) -> dict[str, Any]:
    """Generate twice with `seed` and once with `other_seed`, verifying 100% hash match and >80% diff."""
    alt_seed = other_seed if other_seed is not None else seed + 1
    profile = analyze_codebase(target_dir)

    tmp_root = Path(tempfile.mkdtemp(prefix="veritask_rep_"))
    try:
        run_a_dir = tmp_root / "run_a"
        run_b_dir = tmp_root / "run_b"
        run_c_dir = tmp_root / "run_c"

        for run_dir, s in ((run_a_dir, seed), (run_b_dir, seed), (run_c_dir, alt_seed)):
            run_dir.mkdir(parents=True, exist_ok=True)
            for tmpl, params in propose_tasks(profile, count=count, seed=s):
                materialize_task(tmpl, params, target_dir, profile, s, run_dir)

        rows_a = _snapshot_hashes(run_a_dir)
        rows_b = _snapshot_hashes(run_b_dir)
        rows_c = _snapshot_hashes(run_c_dir)

        comparisons: list[dict[str, Any]] = []
        matching = 0
        b_by_id = {r["task_id"]: r for r in rows_b}
        for ra in rows_a:
            rb = b_by_id.get(ra["task_id"])
            is_match = rb is not None and ra == rb
            if is_match:
                matching += 1
            comparisons.append(
                {
                    "task_id": ra["task_id"],
                    "template_id": ra["template_id"],
                    "run_a_task_md_sha": ra["task_md_sha"],
                    "run_b_task_md_sha": rb["task_md_sha"] if rb else "",
                    "run_a_patch_sha": ra["patch_sha"],
                    "run_b_patch_sha": rb["patch_sha"] if rb else "",
                    "run_a_tests_sha": ra["hidden_tests_sha"],
                    "run_b_tests_sha": rb["hidden_tests_sha"] if rb else "",
                    "match": is_match,
                }
            )

        total = len(rows_a)
        repeatability_rate = round(matching / total, 4) if total else 0.0

        ids_a = {r["task_id"] for r in rows_a}
        ids_c = {r["task_id"] for r in rows_c}
        diff_count = len(ids_c - ids_a)
        seed_sensitivity_pct = round(100.0 * diff_count / len(ids_c), 2) if ids_c else 0.0

        # Cross-run validation stability on first task
        first_task = run_a_dir / rows_a[0]["task_id"]
        v1 = validate_task(first_task, flake_runs=2, run_mutation=False)
        v2 = validate_task(first_task, flake_runs=2, run_mutation=False)
        cross_run_identical = (
            v1.passed == v2.passed
            and [(g.gate, g.passed) for g in v1.gates] == [(g.gate, g.passed) for g in v2.gates]
        )

        return {
            "seed": seed,
            "other_seed": alt_seed,
            "count": count,
            "matching": matching,
            "total": total,
            "repeatability_rate": repeatability_rate,
            "seed_sensitivity_pct": seed_sensitivity_pct,
            "cross_run_validation_identical": cross_run_identical,
            "comparisons": comparisons,
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
