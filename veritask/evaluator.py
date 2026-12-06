"""Evaluation harness for scoring solvers across VeriTask tasks."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from veritask.models import SolverResult, TaskSpec
from veritask.patching import PatchError, apply_unified_diff
from veritask.sandbox import Sandbox
from veritask.solvers.base import Solver
from veritask.solvers.noop import NoopSolver
from veritask.solvers.reference import ReferenceSolver


def get_solver(name: str) -> Solver:
    """Instantiate a built-in solver by name ('noop', 'reference', or 'llm')."""
    if name == "noop":
        return NoopSolver()
    if name == "reference":
        return ReferenceSolver()
    if name == "llm":
        from veritask.solvers.llm import LLMSolver

        return LLMSolver()
    raise ValueError(f"Unknown solver: {name!r}. Expected 'noop', 'reference', or 'llm'.")


def evaluate_task(
    task_dir: Path,
    solver: Solver,
    use_docker: bool = False,
) -> SolverResult:
    """Evaluate a single solver against one task directory inside an isolated workdir."""
    task_dir = Path(task_dir).resolve()
    spec = TaskSpec.model_validate_json((task_dir / "task.json").read_text(encoding="utf-8"))
    base_repo = task_dir / "base_repo"
    hidden_tests = task_dir / "hidden_tests"

    f2p_total = len(spec.fail_to_pass)
    p2p_total = len(spec.pass_to_pass)

    tmp_root = Path(tempfile.mkdtemp(prefix="veritask_eval_"))
    try:
        workdir = tmp_root / "workdir"
        shutil.copytree(
            base_repo,
            workdir,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", "*.pyc"),
        )

        patch_text = solver.solve(task_dir, workdir)
        if patch_text.strip():
            try:
                apply_unified_diff(workdir, patch_text)
            except PatchError as exc:
                return SolverResult(
                    task_id=spec.task_id,
                    solver=solver.name,
                    resolved=False,
                    f2p_passed=0,
                    f2p_total=f2p_total,
                    p2p_passed=0,
                    p2p_total=p2p_total,
                    score=0.0,
                    notes=f"Patch failed to apply: {exc}",
                )

        sbx = Sandbox(workdir, use_docker=use_docker)
        hidden_outcome = sbx.run_pytest(tests_dir=hidden_tests, seed=0)
        baseline_outcome = sbx.run_pytest(tests_dir=None, seed=0)

        f2p_passed = 0
        for node_id in spec.fail_to_pass:
            if node_id.startswith("hidden_tests/"):
                if hidden_outcome.outcomes.get(node_id) == "passed":
                    f2p_passed += 1
            else:
                if baseline_outcome.outcomes.get(node_id) == "passed":
                    f2p_passed += 1

        p2p_passed = sum(
            1 for node_id in spec.pass_to_pass if baseline_outcome.outcomes.get(node_id) == "passed"
        )

        all_p2p_ok = p2p_passed == p2p_total
        all_f2p_ok = f2p_total > 0 and f2p_passed == f2p_total
        resolved = all_f2p_ok and all_p2p_ok
        score = round(f2p_passed / f2p_total, 4) if (all_p2p_ok and f2p_total > 0) else 0.0

        return SolverResult(
            task_id=spec.task_id,
            solver=solver.name,
            resolved=resolved,
            f2p_passed=f2p_passed,
            f2p_total=f2p_total,
            p2p_passed=p2p_passed,
            p2p_total=p2p_total,
            score=score,
        )
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def evaluate_tasks(
    task_dirs: list[Path],
    solver: Solver,
    out_path: Path | None = None,
    use_docker: bool = False,
) -> dict[str, Any]:
    """Evaluate a solver across multiple task directories and optionally write JSON report."""
    results = [evaluate_task(tdir, solver, use_docker=use_docker) for tdir in task_dirs]
    total = len(results)
    resolved_count = sum(1 for r in results if r.resolved)
    resolved_rate = round(resolved_count / total, 4) if total > 0 else 0.0
    mean_score = round(sum(r.score for r in results) / total, 4) if total > 0 else 0.0

    payload: dict[str, Any] = {
        "solver": solver.name,
        "total": total,
        "resolved_count": resolved_count,
        "resolved_rate": resolved_rate,
        "mean_score": mean_score,
        "results": [r.model_dump() for r in results],
    }
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(payload, indent=2) + "\n")
    return payload
