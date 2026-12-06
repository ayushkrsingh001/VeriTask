"""Chart, summary.json, and report.md generator for VeriTask."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", tempfile.gettempdir())
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from veritask.metrics import (
    compute_diversity_metrics,
    compute_reliability_metrics,
    run_validator_self_test,
)


def _generate_charts(
    diversity: dict[str, Any],
    reliability: dict[str, Any],
    charts_dir: Path,
) -> list[str]:
    charts_dir.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    # 1. Distribution bar chart (template, category, type)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for ax, title, counts, color in [
        (axes[0], "By Template", diversity["template_counts"], "#2563eb"),
        (axes[1], "By Category", diversity["category_counts"], "#059669"),
        (axes[2], "By Task Type", diversity["type_counts"], "#d97706"),
    ]:
        keys = list(counts.keys())
        vals = list(counts.values())
        ax.barh(keys, vals, color=color)
        ax.set_title(title)
        ax.set_xlabel("Tasks")
        ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    dist_path = charts_dir / "distribution.png"
    fig.savefig(dist_path, dpi=140)
    plt.close(fig)
    generated.append(dist_path.name)

    # 2. TF-IDF cosine similarity heatmap
    mat = np.array(diversity["similarity_matrix"], dtype=float)
    labels = diversity["task_labels"]
    if mat.size > 0:
        fig, ax = plt.subplots(figsize=(7.5, 6.5))
        im = ax.imshow(mat, cmap="YlOrRd", vmin=0.0, vmax=1.0)
        ax.set_xticks(range(len(labels)))
        ax.set_yticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=7)
        ax.set_yticklabels(labels, fontsize=7)
        ax.set_title(f"TASK.md TF-IDF Cosine Similarity (mean={diversity['mean_tfidf_similarity']:.3f})")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        fig.tight_layout()
        heat_path = charts_dir / "similarity_heatmap.png"
        fig.savefig(heat_path, dpi=140)
        plt.close(fig)
        generated.append(heat_path.name)

    # 3. Difficulty spread chart
    diff_counts = diversity["difficulty_counts"]
    fig, ax = plt.subplots(figsize=(6, 4))
    tiers = ["easy", "medium", "hard"]
    vals = [diff_counts.get(t, 0) for t in tiers]
    ax.bar(tiers, vals, color=["#10b981", "#f59e0b", "#ef4444"])
    ax.set_title("Difficulty Spread")
    ax.set_ylabel("Number of Tasks")
    fig.tight_layout()
    diff_path = charts_dir / "difficulty_spread.png"
    fig.savefig(diff_path, dpi=140)
    plt.close(fig)
    generated.append(diff_path.name)

    # 4. Solver comparison + gate pass rates
    solvers = reliability.get("solvers", {})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    if solvers:
        s_names = list(solvers.keys())
        s_rates = [solvers[k]["resolved_rate"] * 100.0 for k in s_names]
        axes[0].bar(s_names, s_rates, color=["#ef4444" if k == "noop" else "#10b981" for k in s_names])
        axes[0].set_ylim(0, 110)
        axes[0].set_ylabel("Resolved (%)")
        axes[0].set_title("Solver Pass Rates")
    else:
        axes[0].set_title("Solver Pass Rates (no runs)")

    gate_stats = reliability.get("gate_stats", {})
    g_names = list(gate_stats.keys())
    g_rates = [gate_stats[g]["pass_rate"] * 100.0 for g in g_names]
    axes[1].bar(g_names, g_rates, color="#2563eb")
    axes[1].set_ylim(0, 110)
    axes[1].set_ylabel("Pass Rate (%)")
    axes[1].set_title("Validation Gate Pass Rates")
    fig.tight_layout()
    solv_path = charts_dir / "solver_comparison.png"
    fig.savefig(solv_path, dpi=140)
    plt.close(fig)
    generated.append(solv_path.name)

    return generated


def generate_report(
    tasks_dir: Path,
    rejected_dir: Path,
    reports_dir: Path,
) -> dict[str, Any]:
    """Build summary.json, charts, and report.md from task outputs."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    charts_dir = reports_dir / "charts"

    accepted_dirs = (
        sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.json").exists())
        if tasks_dir.exists()
        else []
    )
    rejected_dirs = (
        sorted(p for p in rejected_dir.iterdir() if p.is_dir() and (p / "task.json").exists())
        if rejected_dir.exists()
        else []
    )

    eval_reports: dict[str, dict[str, Any]] = {}
    for eval_file in sorted(reports_dir.glob("eval_*.json")):
        solver_name = eval_file.stem.replace("eval_", "", 1)
        eval_reports[solver_name] = json.loads(eval_file.read_text(encoding="utf-8"))

    diversity = compute_diversity_metrics(accepted_dirs)
    reliability = compute_reliability_metrics(accepted_dirs, rejected_dirs, eval_reports)

    repeatability_path = reports_dir / "repeatability.json"
    repeatability = (
        json.loads(repeatability_path.read_text(encoding="utf-8"))
        if repeatability_path.exists()
        else {}
    )

    self_test: dict[str, Any] = {}
    if accepted_dirs:
        from veritask.models import TaskSpec, TaskType

        preferred_dir = accepted_dirs[0]
        for cand in accepted_dirs:
            spec = TaskSpec.model_validate_json((cand / "task.json").read_text(encoding="utf-8"))
            if spec.template_id == "discount_codes":
                preferred_dir = cand
                break
            if spec.task_type == TaskType.FEATURE and preferred_dir == accepted_dirs[0]:
                preferred_dir = cand
        self_test = run_validator_self_test(preferred_dir)

    charts = _generate_charts(diversity, reliability, charts_dir)

    summary: dict[str, Any] = {
        "diversity": diversity,
        "reliability": reliability,
        "repeatability": repeatability,
        "validator_self_test": self_test,
        "charts": charts,
    }
    with (reports_dir / "summary.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(summary, indent=2) + "\n")

    md = _render_markdown_report(summary)
    with (reports_dir / "report.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)

    return summary


def _render_markdown_report(summary: dict[str, Any]) -> str:
    div = summary["diversity"]
    rel = summary["reliability"]
    rep = summary["repeatability"]
    st = summary["validator_self_test"]

    lines: list[str] = [
        "# VeriTask Benchmark Evidence Report",
        "",
        "## 1. Executive Summary",
        "",
        f"- **Accepted tasks:** {rel['accepted_count']} (across {div['unique_templates']} templates, {div['unique_types']} task types)",
        f"- **Rejected tasks:** {rel['rejected_count']}",
        f"- **Flake rate (5 runs/task):** {rel['mean_flake_rate']:.4f}",
        f"- **Mean mutation score:** {rel['mean_mutation_score']:.4f}",
        f"- **Mean pairwise TF-IDF similarity:** {div['mean_tfidf_similarity']:.4f} (target < 0.55)",
        f"- **Mean Jaccard file-footprint distance:** {div['mean_jaccard_distance']:.4f} (target > 0.40)",
        f"- **Parameter uniqueness:** {div['parameter_uniqueness_pct']:.1f}%",
        "",
        "## 2. Diversity Evidence",
        "",
        f"- **Difficulty spread:** easy={div['difficulty_counts']['easy']}, medium={div['difficulty_counts']['medium']}, hard={div['difficulty_counts']['hard']}",
        "",
        "![Task Distribution](charts/distribution.png)",
        "",
        "![TF-IDF Cosine Similarity Heatmap](charts/similarity_heatmap.png)",
        "",
        "![Difficulty Spread](charts/difficulty_spread.png)",
        "",
        "### Same Template, Different Params (`discount_codes`)",
        "",
        "```diff",
        div["same_template_diff"].get("diff", "").rstrip(),
        "```",
        "",
        "## 3. Reliability Evidence",
        "",
        "| Gate | Name | Passed | Total | Pass Rate |",
        "|---|---|---|---|---|",
    ]
    for gid, ginfo in rel["gate_stats"].items():
        lines.append(
            f"| {gid} | {ginfo['name']} | {ginfo['passed']} | {ginfo['total']} | {ginfo['pass_rate'] * 100:.1f}% |"
        )

    lines.extend(["", "### Solver Evaluation", "", "| Solver | Resolved | Total | Resolved % | Mean Score |", "|---|---|---|---|---|"])
    for sname, sinfo in rel["solvers"].items():
        lines.append(
            f"| {sname} | {sinfo['resolved_count']} | {sinfo['total']} | {sinfo['resolved_rate'] * 100:.1f}% | {sinfo['mean_score']:.2f} |"
        )

    lines.extend(["", "![Solver & Gate Comparison](charts/solver_comparison.png)", ""])

    if rel["rejected_reasons"]:
        lines.append("### Rejected Candidates")
        lines.append("")
        for item in rel["rejected_reasons"]:
            lines.append(f"- `{item['task_id']}`: {', '.join(item['failed_gates'])}")
        lines.append("")

    if st:
        lines.extend(
            [
                "### Validator Self-Test (Sabotage Checks)",
                "",
                f"- **Tested on task:** `{st['source_task_id']}`",
                f"- **Weakened tests caught by G6:** `{st['weakened_tests_caught_by_g6']}` (mutation_score={st['weakened_tests_mutation_score']}, details: {st['weakened_tests_g6_details']})",
                f"- **Broken reference patch caught by G3:** `{st['broken_patch_caught_by_g3']}` (details: {st['broken_patch_g3_details']})",
                "",
            ]
        )

    lines.extend(["## 4. Repeatability Evidence", ""])
    if rep:
        lines.extend(
            [
                f"- **Same-seed repeatability (`seed={rep['seed']}`):** {rep['matching']}/{rep['total']} ({rep['repeatability_rate'] * 100:.1f}%)",
                f"- **Seed sensitivity (`seed={rep['seed']}` vs `seed={rep['other_seed']}`):** {rep['seed_sensitivity_pct']:.1f}% different task IDs (target > 80%)",
                f"- **Cross-run validation stability:** `{rep['cross_run_validation_identical']}`",
            ]
        )
    else:
        lines.append("- Repeatability check has not been run yet.")

    return "\n".join(lines) + "\n"
