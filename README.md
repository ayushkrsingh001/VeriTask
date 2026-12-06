# VeriTask

**A reusable pipeline that takes an existing codebase and automatically produces realistic software-engineering tasks—each with written requirements, an interface contract, a working reference solution, and automated tests—then proves the tasks are valid, reliable, diverse, and repeatable.**

---

## Architecture

```
              ┌────────────────────────────────────────────────────────────┐
 Codebase ──► │ 1. ANALYZE   AST scan: modules, classes, functions, tests  │
 (ShopLite)   └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 2. PROPOSE   Pick templates + sample params (seeded RNG)   │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 3. SPECIFY   Render requirements (REQ-ids) + interface     │
              │              contract (exact signatures/exceptions)        │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 4. MATERIALIZE  Render reference solution files + hidden   │
              │                 tests; build base snapshot (+bug inject)   │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 5. VALIDATE  Sandbox gates G1..G8                          │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 6. EVALUATE  Run solvers (noop / reference) → score        │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 7. REPORT    Diversity · Reliability · Repeatability       │
              └────────────────────────────────────────────────────────────┘
```

All default operations run **100% offline with no API keys** and are **deterministic** for a given `--seed`.

---

## Quick Start

```bash
# Install dependencies and editable package, then run the full 12-task demo pipeline
make demo
```

Or run step-by-step with Python:

```bash
pip install -r requirements.txt
pip install -e . --no-deps --no-build-isolation
python -m veritask run-all --count 12 --seed 42
```

Launch the interactive Streamlit dashboard:

```bash
streamlit run dashboard/app.py
```

Run VeriTask's own test suite:

```bash
pytest -q
```

---

## Command Reference

| Command | Description |
|---|---|
| `veritask analyze --target targets/shoplite` | AST-scan repo + collect tests; saves `output/reports/profile.json` |
| `veritask generate --target targets/shoplite --count 12 --seed 42 --out output/tasks` | Generate 12 deterministic tasks |
| `veritask validate --all [--runs 5] [--docker]` | Run gates G1–G8; move rejected tasks to `output/rejected/` |
| `veritask evaluate --solver noop\|reference [--all \| --task <id>]` | Score solvers and write `output/reports/eval_<solver>.json` |
| `veritask repeatability --count 12 --seed 42` | Generate twice with same seed (100% match) and once with another seed |
| `veritask report` | Build `output/reports/summary.json`, `report.md`, and PNG charts |
| `veritask run-all --count 12 --seed 42` | End-to-end pipeline + invariant enforcement |
| `veritask list` | List tasks with template, type, difficulty, and validation status |
| `veritask show <task_id>` | Print `TASK.md` and per-gate validation results |

*(If `veritask` is not on your shell `PATH`, invoke `python -m veritask ...`.)*

---

## How a Task Is Born (`discount_codes` Walkthrough)

1. **Analyze**: `Analyzer` inspects `targets/shoplite` and discovers `OrderService`, `InMemoryRepo`, and `Clock` plus 35 baseline pytest tests.
2. **Propose**: `Proposer` sees `discount_codes` requires `[OrderService, InMemoryRepo, Clock]` and samples parameters with `random.Random(42)` (e.g. `kind=percent`, `value_percent=15`, `min_subtotal=2000`, `max_uses=3`, `has_expiry=true`, `case_sensitive=false`, `rounding=half_up`).
3. **Specify**: `Specifier` renders `requirements.md.j2` into numbered `REQ-1..REQ-10` requirements and the `<!-- CONTRACT -->` interface contract, producing `TASK.md`.
4. **Materialize**: `Materializer` snapshots ShopLite into `base_repo/`, renders `solution/*.j2` in a temp directory to compute `reference.patch`, renders `hidden_tests/test_discount_codes.py`, and splits ~30% of tests into `public_tests/`.
5. **Validate**: Gates G1–G8 confirm baseline green, F2P fail-before, reference pass-after, 0.0 flake rate across 5 seeded runs, 100% `REQ-n` coverage, >= 70% AST mutation kill rate, non-triviality (`noop` = 0%), and zero hidden-test/solution leakage.

---

## Validation Gates (G1–G8)

| Gate | Name | Purpose |
|---|---|---|
| **G1** | `baseline_green` | Existing repo tests pass on `base_repo/` (or non-bug P2P subset for `bugfix`) |
| **G2** | `fail_before` | Every F2P test fails or errors on unmodified `base_repo/` (rejects trivial tasks) |
| **G3** | `pass_after_reference` | Applying `reference.patch` makes all F2P and all P2P tests pass |
| **G4** | `stability_flake` | Re-runs G3 5 times with varying `PYTHONHASHSEED` and `--randomly-seed`; requires `flake_rate == 0.0` |
| **G5** | `requirement_coverage` | Every `REQ-n` is referenced by `>= 1` `@pytest.mark.req` test and every test is tagged |
| **G6** | `mutation_sensitivity` | Generates `<= 12` AST mutants on changed lines of `reference.patch`; requires `>= 70%` killed |
| **G7** | `non_trivial` | Confirms `noop` solver fails to resolve the task |
| **G8** | `no_leakage` | Verifies `TASK.md`, `base_repo/`, and `public_tests/` contain no hidden-only assertions or solution body lines |

---

## Adding a New Template

1. Create `veritask/templates/<template_id>/template.yaml` with `id`, `title`, `task_type`, `category`, `requires`, `files_to_modify`, and `params`.
2. Add `requirements.md.j2` with `- REQ-n: ...` lines above `<!-- CONTRACT -->` and exact API signatures below.
3. Add Jinja-parameterized reference implementation files under `solution/` mirroring target repo paths.
4. Add Jinja-parameterized pytest files under `tests/` with `@pytest.mark.req("REQ-n")` on every test function.
5. Verify applicability and 3-seed validation via `pytest tests/test_generation.py -k <template_id>`.

---

## Pointing VeriTask at a Different Codebase

Pass `--target <path/to/repo>` to `veritask analyze`, `generate`, `repeatability`, or `run-all`:

```bash
python -m veritask analyze --target path/to/your_repo
```

Templates declare `requires: {classes: [...], functions: [...]}` in `template.yaml`, so VeriTask automatically selects only templates whose extension points exist in the target codebase.

---

## Sample Report & Charts

After running `veritask run-all --count 12 --seed 42`, full evidence is written to:
- Report: [output/reports/report.md](output/reports/report.md)
- Machine-readable summary: [output/reports/summary.json](output/reports/summary.json)
- Charts:
  - `output/reports/charts/distribution.png`
  - `output/reports/charts/similarity_heatmap.png`
  - `output/reports/charts/difficulty_spread.png`
  - `output/reports/charts/solver_comparison.png`

---

## Limitations & Future Work

- **Python-only (v1):** AST analysis and mutation generation target Python repositories.
- **Template applicability:** Built-in deterministic templates target ShopLite-like service architectures; optional LLM mode (Section 17 of PRD) can extend generation to arbitrary Python codebases when an API key is configured.
- **Docker sandbox:** Local isolated temp-directory execution works everywhere offline; `--docker` uses `python:3.11-slim` with `--network none` when Docker is available.
