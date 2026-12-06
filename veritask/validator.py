"""Validation gate runner (G1-G8) for generated VeriTask tasks."""

from __future__ import annotations

import ast
import shutil
import tempfile
import time
from pathlib import Path

from veritask.config import FLAKE_RUNS_DEFAULT, MIN_LEAK_LINE_LEN, MUTATION_MAX_MUTANTS, MUTATION_MIN_SCORE
from veritask.hashing import sha256_text
from veritask.models import GateResult, TaskSpec, TaskType, ValidationReport
from veritask.mutation import run_mutation_analysis
from veritask.patching import PatchError, apply_unified_diff, extract_added_source_lines
from veritask.sandbox import Sandbox


def _extract_req_markers(tests_dir: Path) -> tuple[set[str], list[str]]:
    """Parse hidden test files via AST and return (covered_reqs, untagged_test_names)."""
    covered: set[str] = set()
    untagged: list[str] = []

    for test_file in sorted(tests_dir.glob("test_*.py")):
        source = test_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(test_file))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("test_"):
                continue
            reqs_for_fn: list[str] = []
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call):
                    func = dec.func
                    is_req_mark = (
                        isinstance(func, ast.Attribute)
                        and func.attr == "req"
                        and isinstance(func.value, ast.Attribute)
                        and func.value.attr == "mark"
                    )
                    if is_req_mark and dec.args:
                        arg0 = dec.args[0]
                        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                            reqs_for_fn.append(arg0.value)
            if not reqs_for_fn:
                untagged.append(f"{test_file.name}::{node.name}")
            else:
                covered.update(reqs_for_fn)

    return covered, untagged


def _extract_assertion_lines(tests_dir: Path) -> set[str]:
    """Return normalized assertion/raises lines (>= MIN_LEAK_LINE_LEN) from test files."""
    lines_out: set[str] = set()
    for test_file in sorted(tests_dir.glob("test_*.py")):
        for raw in test_file.read_text(encoding="utf-8").splitlines():
            stripped = " ".join(raw.strip().split())
            if len(stripped) < MIN_LEAK_LINE_LEN:
                continue
            if stripped.startswith("assert ") or "pytest.raises(" in stripped:
                lines_out.add(stripped)
    return lines_out


def _normalized_lines(text: str) -> set[str]:
    out: set[str] = set()
    for raw in text.splitlines():
        norm = " ".join(raw.strip().split())
        if len(norm) >= MIN_LEAK_LINE_LEN:
            out.add(norm)
    return out


def validate_task(
    task_dir: Path,
    flake_runs: int = FLAKE_RUNS_DEFAULT,
    use_docker: bool = False,
    run_mutation: bool = True,
) -> ValidationReport:
    """Run validation gates G1-G8 on a single task directory and write validation_report.json."""
    task_dir = Path(task_dir).resolve()
    spec = TaskSpec.model_validate_json((task_dir / "task.json").read_text(encoding="utf-8"))
    base_repo = task_dir / "base_repo"
    hidden_tests = task_dir / "hidden_tests"
    public_tests = task_dir / "public_tests"
    task_md_path = task_dir / "TASK.md"
    patch_path = task_dir / "reference.patch"
    patch_text = patch_path.read_text(encoding="utf-8") if patch_path.exists() else ""
    patch_sha = sha256_text(patch_text)

    gates: list[GateResult] = []

    # G1: Baseline green
    t0 = time.monotonic()
    g1_outcome = Sandbox(base_repo, use_docker=use_docker).run_pytest(tests_dir=None, seed=0)
    if spec.task_type == TaskType.BUGFIX:
        p2p_failures = [
            n for n in spec.pass_to_pass if g1_outcome.outcomes.get(n) != "passed"
        ]
        g1_passed = len(spec.pass_to_pass) >= 1 and not p2p_failures
        g1_details = (
            f"P2P baseline: {len(spec.pass_to_pass)} passed"
            if g1_passed
            else f"Bugfix P2P failures: {p2p_failures}"
        )
    else:
        failures = [n for n, s in g1_outcome.outcomes.items() if s != "passed"]
        g1_passed = g1_outcome.returncode == 0 and len(g1_outcome.outcomes) > 0 and not failures
        g1_details = (
            f"All {len(g1_outcome.outcomes)} baseline tests passed."
            if g1_passed
            else f"Baseline failures: {failures}"
        )
    gates.append(
        GateResult(
            gate="G1",
            name="baseline_green",
            passed=g1_passed,
            details=g1_details,
            duration_s=round(time.monotonic() - t0, 3),
        )
    )

    # G2: Fail-before
    t0 = time.monotonic()
    g2_hidden = Sandbox(base_repo, use_docker=use_docker).run_pytest(tests_dir=hidden_tests, seed=0)
    unexpected_pass = [n for n, s in g2_hidden.outcomes.items() if s == "passed"]
    if spec.task_type == TaskType.BUGFIX:
        for node_id in spec.fail_to_pass:
            if not node_id.startswith("hidden_tests/") and g1_outcome.outcomes.get(node_id) == "passed":
                unexpected_pass.append(node_id)
    g2_passed = len(g2_hidden.outcomes) > 0 and not unexpected_pass
    g2_details = (
        f"All {len(g2_hidden.outcomes)} hidden tests fail before fix."
        if g2_passed
        else f"Unexpectedly passing F2P tests: {unexpected_pass}"
    )
    gates.append(
        GateResult(
            gate="G2",
            name="fail_before",
            passed=g2_passed,
            details=g2_details,
            duration_s=round(time.monotonic() - t0, 3),
        )
    )

    # Prepare patched repo for G3 & G4
    tmp_patched_root = Path(tempfile.mkdtemp(prefix="veritask_val_"))
    flake_rate = 0.0
    g3_passed = False
    g3_details = ""
    g4_passed = False
    g4_details = ""

    try:
        patched_repo = tmp_patched_root / "patched"
        shutil.copytree(
            base_repo,
            patched_repo,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", "*.pyc"),
        )
        t0 = time.monotonic()
        try:
            apply_unified_diff(patched_repo, patch_text)
            patch_ok = True
        except PatchError as exc:
            patch_ok = False
            g3_details = f"Reference patch failed to apply: {exc}"

        if patch_ok:
            sbx_patched = Sandbox(patched_repo, use_docker=use_docker)
            g3_f2p = sbx_patched.run_pytest(tests_dir=hidden_tests, seed=1)
            g3_p2p = sbx_patched.run_pytest(tests_dir=None, seed=1)
            f2p_bad = [n for n, s in g3_f2p.outcomes.items() if s != "passed"]
            p2p_bad = [n for n, s in g3_p2p.outcomes.items() if s != "passed"]
            g3_passed = (
                g3_f2p.returncode == 0
                and g3_p2p.returncode == 0
                and len(g3_f2p.outcomes) > 0
                and not f2p_bad
                and not p2p_bad
            )
            if g3_passed:
                g3_details = (
                    f"All {len(g3_f2p.outcomes)} F2P and {len(g3_p2p.outcomes)} P2P tests pass."
                )
            else:
                g3_details = f"F2P failures={f2p_bad}; P2P failures={p2p_bad}"
        gates.append(
            GateResult(
                gate="G3",
                name="pass_after_reference",
                passed=g3_passed,
                details=g3_details,
                duration_s=round(time.monotonic() - t0, 3),
            )
        )

        # G4: Stability / flake check
        t0 = time.monotonic()
        if not g3_passed:
            flake_rate = 1.0
            g4_passed = False
            g4_details = "Skipped stability check because G3 failed."
        else:
            sbx_patched = Sandbox(patched_repo, use_docker=use_docker)
            baseline_vec: tuple[tuple[str, str], ...] | None = None
            differing = 0
            for run_idx in range(flake_runs):
                run_seed = 100 + run_idx * 37
                f2p_out = sbx_patched.run_pytest(tests_dir=hidden_tests, seed=run_seed)
                p2p_out = sbx_patched.run_pytest(tests_dir=None, seed=run_seed)
                combined = tuple(
                    sorted(
                        [(f"f2p::{k}", v) for k, v in f2p_out.outcomes.items()]
                        + [(f"p2p::{k}", v) for k, v in p2p_out.outcomes.items()]
                    )
                )
                if baseline_vec is None:
                    baseline_vec = combined
                elif combined != baseline_vec:
                    differing += 1
                if any(v != "passed" for _, v in combined):
                    if combined == baseline_vec:
                        differing += 1
            flake_rate = round(differing / flake_runs, 4) if flake_runs > 0 else 0.0
            g4_passed = flake_rate == 0.0
            g4_details = f"{flake_runs} runs completed; differing_runs={differing}, flake_rate={flake_rate}"
        gates.append(
            GateResult(
                gate="G4",
                name="stability_flake",
                passed=g4_passed,
                details=g4_details,
                duration_s=round(time.monotonic() - t0, 3),
            )
        )
    finally:
        shutil.rmtree(tmp_patched_root, ignore_errors=True)

    # G5: Requirement coverage
    t0 = time.monotonic()
    covered_reqs, untagged = _extract_req_markers(hidden_tests)
    expected_reqs = {r.id for r in spec.requirements}
    missing_reqs = sorted(expected_reqs - covered_reqs)
    g5_passed = not missing_reqs and not untagged
    g5_details = (
        f"All {len(expected_reqs)} requirements covered across tagged tests."
        if g5_passed
        else f"Missing reqs={missing_reqs}; untagged tests={untagged}"
    )
    gates.append(
        GateResult(
            gate="G5",
            name="requirement_coverage",
            passed=g5_passed,
            details=g5_details,
            duration_s=round(time.monotonic() - t0, 3),
        )
    )

    # G6: Mutation sensitivity
    t0 = time.monotonic()
    mutation_score: float | None = None
    if not run_mutation:
        g6_passed = True
        g6_details = "Mutation check skipped."
    elif not g3_passed:
        mutation_score = 0.0
        g6_passed = False
        g6_details = "Skipped mutation testing because G3 failed."
    else:
        m_score, killed, total, survivors = run_mutation_analysis(
            base_repo=base_repo,
            patch_text=patch_text,
            hidden_tests_dir=hidden_tests,
            seed=spec.seed,
            max_mutants=MUTATION_MAX_MUTANTS,
            use_docker=use_docker,
        )
        mutation_score = m_score
        g6_passed = m_score >= MUTATION_MIN_SCORE
        g6_details = (
            f"Killed {killed}/{total} mutants (score={m_score:.2f})."
            if g6_passed
            else f"Killed {killed}/{total} (score={m_score:.2f} < {MUTATION_MIN_SCORE:.2f}); survivors={survivors}"
        )
    gates.append(
        GateResult(
            gate="G6",
            name="mutation_sensitivity",
            passed=g6_passed,
            details=g6_details,
            duration_s=round(time.monotonic() - t0, 3),
        )
    )

    # G7: Non-trivial (noop fails)
    t0 = time.monotonic()
    noop_f2p_passed = sum(1 for s in g2_hidden.outcomes.values() if s == "passed")
    g7_passed = len(g2_hidden.outcomes) > 0 and noop_f2p_passed < len(g2_hidden.outcomes)
    g7_details = (
        f"Noop solver resolves 0/{len(g2_hidden.outcomes)} hidden tests (non-trivial)."
        if g7_passed
        else f"Noop solver passed {noop_f2p_passed}/{len(g2_hidden.outcomes)} hidden tests."
    )
    gates.append(
        GateResult(
            gate="G7",
            name="non_trivial",
            passed=g7_passed,
            details=g7_details,
            duration_s=round(time.monotonic() - t0, 3),
        )
    )

    # G8: No leakage
    t0 = time.monotonic()
    all_hidden_assertions = _extract_assertion_lines(hidden_tests)
    public_assertions = _extract_assertion_lines(public_tests) if public_tests.exists() else set()
    hidden_only_assertions = all_hidden_assertions - public_assertions

    # Only check newly added reference solution lines that weren't already in base_repo
    base_source_lines: set[str] = set()
    base_all_lines: set[str] = set()
    for py_file in base_repo.rglob("*.py"):
        if "__pycache__" in py_file.parts:
            continue
        file_lines = _normalized_lines(py_file.read_text(encoding="utf-8"))
        base_all_lines.update(file_lines)
        rel_parts = py_file.relative_to(base_repo).parts
        if "tests" not in rel_parts:
            base_source_lines.update(file_lines)

    ref_added_lines: set[str] = set()
    for raw_line in extract_added_source_lines(patch_text):
        norm = " ".join(raw_line.strip().split())
        if (
            len(norm) >= MIN_LEAK_LINE_LEN
            and not norm.startswith(("#", '"""', "'''", "import ", "from "))
        ):
            ref_added_lines.add(norm)
    # Exclude lines already legitimately in base_repo (e.g., bugfix restoring original code line)
    if spec.task_type == TaskType.BUGFIX:
        new_ref_lines: set[str] = set()
    else:
        new_ref_lines = ref_added_lines - base_all_lines

    leaks: list[str] = []
    task_md_lines = _normalized_lines(task_md_path.read_text(encoding="utf-8"))
    leaked_in_task_md = sorted(task_md_lines & (all_hidden_assertions | new_ref_lines))
    if leaked_in_task_md:
        leaks.append(f"TASK.md leaks: {leaked_in_task_md[:3]}")

    leaked_in_base = sorted(
        (base_source_lines & all_hidden_assertions) | (base_all_lines & new_ref_lines)
    )
    if leaked_in_base:
        leaks.append(f"base_repo leaks: {leaked_in_base[:3]}")

    if public_tests.exists():
        pub_all_lines: set[str] = set()
        for pub_file in public_tests.glob("*.py"):
            pub_all_lines.update(_normalized_lines(pub_file.read_text(encoding="utf-8")))
        leaked_in_pub = sorted(pub_all_lines & (hidden_only_assertions | new_ref_lines))
        if leaked_in_pub:
            leaks.append(f"public_tests leaks: {leaked_in_pub[:3]}")

    g8_passed = not leaks
    g8_details = "No hidden-test or reference-solution leakage detected." if g8_passed else "; ".join(leaks)
    gates.append(
        GateResult(
            gate="G8",
            name="no_leakage",
            passed=g8_passed,
            details=g8_details,
            duration_s=round(time.monotonic() - t0, 3),
        )
    )

    all_passed = all(g.passed for g in gates)
    report = ValidationReport(
        task_id=spec.task_id,
        gates=gates,
        passed=all_passed,
        flake_runs=flake_runs if g3_passed else 0,
        flake_rate=flake_rate,
        mutation_score=mutation_score,
        reference_patch_sha=patch_sha,
    )
    with (task_dir / "validation_report.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(report.model_dump_json(indent=2) + "\n")
    return report
