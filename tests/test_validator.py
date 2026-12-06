"""Unit and sabotage tests for validation gates G1-G8."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from veritask.analyzer import analyze_codebase
from veritask.materializer import materialize_task
from veritask.proposer import propose_tasks
from veritask.validator import validate_task

SHOPLITE_DIR = Path("targets/shoplite")


@pytest.fixture
def sample_task(tmp_path: Path) -> Path:
    profile = analyze_codebase(SHOPLITE_DIR)
    proposals = propose_tasks(profile, count=3, seed=42)
    # Pick discount_codes task from proposals
    dc_pair = next((t, p) for t, p in proposals if t.id == "discount_codes")
    return materialize_task(dc_pair[0], dc_pair[1], SHOPLITE_DIR, profile, 42, tmp_path / "base")


def _gate(report, gate_id: str):
    return next(g for g in report.gates if g.gate == gate_id)


def test_valid_task_passes_all_gates(sample_task: Path) -> None:
    report = validate_task(sample_task, flake_runs=2, run_mutation=True)
    assert report.passed
    assert report.flake_rate == 0.0
    assert report.mutation_score is not None and report.mutation_score >= 0.70


def test_sabotage_already_passing_tests_fails_g2(sample_task: Path, tmp_path: Path) -> None:
    bad = tmp_path / "sabotage_g2"
    shutil.copytree(sample_task, bad)
    test_file = next((bad / "hidden_tests").glob("test_*.py"))
    test_file.write_text(
        'import pytest\n\n@pytest.mark.req("REQ-1")\ndef test_trivial() -> None:\n    assert 1 + 1 == 2\n',
        encoding="utf-8",
    )
    report = validate_task(bad, flake_runs=1, run_mutation=False)
    assert not _gate(report, "G2").passed
    assert not report.passed


def test_sabotage_broken_reference_patch_fails_g3(sample_task: Path, tmp_path: Path) -> None:
    bad = tmp_path / "sabotage_g3"
    shutil.copytree(sample_task, bad)
    (bad / "reference.patch").write_text("", encoding="utf-8")
    report = validate_task(bad, flake_runs=1, run_mutation=False)
    assert not _gate(report, "G3").passed
    assert not report.passed


def test_sabotage_flaky_test_fails_g4(sample_task: Path, tmp_path: Path) -> None:
    bad = tmp_path / "sabotage_g4"
    shutil.copytree(sample_task, bad)
    test_file = next((bad / "hidden_tests").glob("test_*.py"))
    original = test_file.read_text(encoding="utf-8")
    # Depends on PYTHONHASHSEED so G4 detects non-deterministic outcome across seeds
    flaky_test = (
        '\nimport os\n'
        '@pytest.mark.req("REQ-1")\n'
        "def test_hash_seed_dependent_flake() -> None:\n"
        '    assert int(os.environ.get("PYTHONHASHSEED", "0")) % 2 == 0\n'
    )
    test_file.write_text(original + flaky_test, encoding="utf-8")
    report = validate_task(bad, flake_runs=5, run_mutation=False)
    assert not _gate(report, "G4").passed
    assert report.flake_rate > 0.0


def test_sabotage_weak_tests_fails_g6(sample_task: Path, tmp_path: Path) -> None:
    bad = tmp_path / "sabotage_g6"
    shutil.copytree(sample_task, bad)
    for tf in (bad / "hidden_tests").glob("test_*.py"):
        new_lines: list[str] = []
        in_raises_block = False
        raises_indent = ""
        for line in tf.read_text(encoding="utf-8").splitlines():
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
        tf.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    report = validate_task(bad, flake_runs=1, run_mutation=True)
    assert not _gate(report, "G6").passed


def test_sabotage_leaked_hidden_test_in_task_md_fails_g8(sample_task: Path, tmp_path: Path) -> None:
    bad = tmp_path / "sabotage_g8"
    shutil.copytree(sample_task, bad)
    test_file = next((bad / "hidden_tests").glob("test_*.py"))
    leaked_line = next(
        line.strip()
        for line in test_file.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("assert ") and len(line.strip()) >= 12
    )
    task_md = bad / "TASK.md"
    task_md.write_text(task_md.read_text(encoding="utf-8") + f"\n{leaked_line}\n", encoding="utf-8")
    report = validate_task(bad, flake_runs=1, run_mutation=False)
    assert not _gate(report, "G8").passed
