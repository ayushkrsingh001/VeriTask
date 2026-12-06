"""Tests verifying every template renders and passes validation under 3 seeds."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from veritask.analyzer import analyze_codebase
from veritask.materializer import materialize_task
from veritask.proposer import _sample_params
from veritask.templates.registry import load_templates
from veritask.validator import validate_task

SHOPLITE_DIR = Path("targets/shoplite")
ALL_TEMPLATE_IDS = [t.id for t in load_templates()]


@pytest.mark.parametrize("template_id", ALL_TEMPLATE_IDS)
def test_template_renders_and_validates_across_three_seeds(
    template_id: str,
    tmp_path: Path,
) -> None:
    profile = analyze_codebase(SHOPLITE_DIR)
    templates = {t.id: t for t in load_templates()}
    template = templates[template_id]

    for idx, seed in enumerate((11, 22, 33)):
        rng = random.Random(seed + idx * 100)
        params = _sample_params(template, rng)
        task_dir = materialize_task(
            template=template,
            params=params,
            target_dir=SHOPLITE_DIR,
            profile=profile,
            seed=seed,
            out_dir=tmp_path / f"seed_{seed}",
        )
        assert (task_dir / "TASK.md").exists()
        assert (task_dir / "reference.patch").exists()
        assert list((task_dir / "hidden_tests").glob("test_*.py"))

        report = validate_task(
            task_dir,
            flake_runs=2 if idx == 0 else 1,
            run_mutation=True,
        )
        failed = [(g.gate, g.name, g.details) for g in report.gates if not g.passed]
        assert report.passed, f"{template_id} seed={seed} failed gates: {failed}"
