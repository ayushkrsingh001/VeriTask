<div align="center">

<img src="assets/veritask-banner.svg" alt="VeriTask Animated Banner" width="100%"/>

<br/>

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-6366F1?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![100% Offline](https://img.shields.io/badge/Mode-100%25%20Offline%20%26%20Deterministic-10B981?style=for-the-badge)](#)
[![Gates G1–G8](https://img.shields.io/badge/Validation-8%20Gates%20(G1–G8)-8B5CF6?style=for-the-badge)](#validation-gates-g1g8)
[![Streamlit Studio](https://img.shields.io/badge/Dashboard-Light%20Glassmorphism%20UI-0EA5E9?style=for-the-badge&logo=streamlit&logoColor=white)](#interactive-dashboard)

**Turn any Python codebase into verified, diverse, and 100% deterministic coding benchmark challenges — complete with numbered requirements, interface contracts, reference patches, mutation-tested hidden suites, and quantitative proof.**

[Quick Start](#-quick-start) • [System Architecture](#-system-architecture) • [Workflow](#-7-stage-pipeline-workflow) • [Validation Gates](#-validation-gates-g1g8) • [Templates](#-task-template--bug-catalog) • [Evidence & Metrics](#-verified-benchmark-evidence) • [CLI](#-cli-reference) • [Dashboard](#-interactive-dashboard)

</div>

---

## Why VeriTask?

Evaluating AI coding agents requires fresh, realistic, **verified** tasks. Hand-written benchmarks suffer from three major failure modes:

| Problem with Manual Benchmarks | How VeriTask Solves It |
|---|---|
| **Slow & expensive to author** | Generates `N` full tasks (`TASK.md`, `reference.patch`, `public_tests/`, `hidden_tests/`) in one command |
| **Data leakage & stale tasks** | Uses **seeded parameter sampling** (`random.Random(seed)`) over composable templates to mint unlimited fresh variants offline |
| **Flaky, trivial, or weak tests** | Enforces **8 isolated sandbox gates (G1–G8)** including 5× random-order flake checks (`0.00` flake) and AST changed-line mutation testing (`92.3%` mean kill rate) |

---

## System Architecture

<div align="center">
  <img src="assets/veritask-architecture.svg" alt="VeriTask Animated System Architecture" width="100%"/>
</div>

### End-to-End Data & Control Flow

```mermaid
flowchart LR
    Repo["Target Codebase<br/>(e.g. ShopLite)"] --> A["1. ANALYZE<br/>AST scan + pytest collect"]
    A --> P["2. PROPOSE<br/>Match requires + seeded RNG"]
    P --> S["3. SPECIFY<br/>REQ-n + Interface Contract"]
    S --> M["4. MATERIALIZE<br/>base_repo + reference.patch + tests"]
    M --> V{"5. VALIDATE<br/>Sandbox Gates G1..G8"}
    V -- "All Pass" --> ACC["output/tasks/&lt;id&gt;/"]
    V -- "Any Gate Fails" --> REJ["output/rejected/&lt;id&gt;/"]
    ACC --> E["6. EVALUATE<br/>Noop (0%) vs Reference (100%)"]
    E --> R["7. REPORT &amp; STUDIO<br/>summary.json · report.md · Charts · UI"]
```

---

## 7-Stage Pipeline Workflow

1. **Analyze (`veritask/analyzer.py`)**
   - Parses all non-test `.py` files with Python `ast` to extract modules, classes, public method signatures, import graphs, and extension points.
   - Collects baseline tests via `pytest --collect-only -q` (`35` tests in `targets/shoplite`) and computes a canonical `base_hash` (`SHA-256`) over sorted source bytes.
2. **Propose (`veritask/proposer.py` & `veritask/templates/registry.py`)**
   - Filters templates whose `requires:` classes/functions exist in the target `CodebaseProfile`.
   - Uses `random.Random(seed)` to select templates round-robin and sample unique `(template_id, params)` combinations with deduplication.
3. **Specify (`veritask/specifier.py`)**
   - Renders `requirements.md.j2` via Jinja2 (`StrictUndefined`), splits numbered `REQ-1..REQ-n` requirements from `<!-- CONTRACT -->`, and generates `TASK.md`.
4. **Materialize (`veritask/materializer.py`, `veritask/bug_injector.py`, `veritask/difficulty.py`)**
   - Snapshots the target repo into `base_repo/` (applying exact-match defect injection for `bugfix` tasks).
   - Renders `solution/*.j2` onto a temporary copy and computes a clean, deterministic `reference.patch` (`veritask/patching.py`, pure Python — no `git` binary required).
   - Renders `hidden_tests/` with `@pytest.mark.req("REQ-n")` tags, extracts ~30% into `public_tests/` via AST splitting, records F2P/P2P node IDs, and scores difficulty (`easy < 5`, `medium 5–9`, `hard > 9`).
5. **Validate (`veritask/validator.py`, `veritask/mutation.py`, `veritask/sandbox.py`)**
   - Runs every candidate task through **Gates G1–G8** inside clean temporary directories (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `pytest_randomly`, `pytest_timeout`, `pytest_jsonreport`, stripped proxy env vars, optional `--docker`).
6. **Evaluate (`veritask/evaluator.py`, `veritask/solvers/`)**
   - Applies solver patches onto clean `base_repo/` copies and scores F2P + P2P test suites (`NoopSolver` → `0%`, `ReferenceSolver` → `100%`, or any custom `Solver`).
7. **Report & Studio (`veritask/metrics.py`, `veritask/reporter.py`, `dashboard/app.py`)**
   - Computes TF-IDF similarity, Jaccard code-footprint distance, gate pass rates, repeatability hashes, and **Validator Self-Test (sabotage checks)**, outputting `report.md`, `summary.json`, PNG charts, and powering the 7-page Streamlit Studio.

---

## Validation Gates (G1–G8)

Every generated task must pass all 8 automated gates to be accepted:

| Gate | Name | Verification Rule |
|---|---|---|
| **G1** | `baseline_green` | Existing repo tests pass on `base_repo/` (for `bugfix`, unrelated `pass_to_pass` tests pass) |
| **G2** | `fail_before` | Every `fail_to_pass` test fails/errors on unmodified `base_repo/` (rejects trivial tasks) |
| **G3** | `pass_after_reference` | Applying `reference.patch` turns 100% of F2P and 100% of P2P tests green |
| **G4** | `stability_flake` | Re-runs G3 **5 times** with different `PYTHONHASHSEED` + `--randomly-seed`; requires `flake_rate == 0.0` |
| **G5** | `requirement_coverage` | Every `REQ-n` is covered by `>= 1` `@pytest.mark.req` test and every test function is tagged |
| **G6** | `mutation_sensitivity` | Generates `<= 12` AST mutants on changed lines of `reference.patch` (`>`↔`>=`, `<`↔`<=`, `+`↔`-`, `==`↔`!=`, `and`↔`or`, constants `±1`, remove `raise`); requires `>= 70%` killed |
| **G7** | `non_trivial` | `NoopSolver` (empty patch) fails to resolve the task |
| **G8** | `no_leakage` | `TASK.md`, `base_repo/`, and `public_tests/` contain zero hidden-only assertion lines or solution body lines |

---

## Task Template & Bug Catalog

### 10 Built-In Templates (`veritask/templates/`)

| Template ID | Type | Category | What It Generates |
|---|---|---|---|
| `discount_codes` *(flagship)* | `feature` | `pricing` | Checkout promo codes (`percent`/`fixed`, `min_subtotal`, `max_uses`, `expiry`, case sensitivity, rounding, atomicity) |
| `pagination_sorting` | `feature` | `catalog` | `InMemoryRepo.list_products_page()` with `page_size` clamping, sorting, and deterministic tie-breakers |
| `order_cancellation` | `feature` | `orders` | `OrderService.cancel()` with expiry window, perishable restock policy, and idempotency |
| `bulk_pricing_tiers` | `feature` | `pricing` | 2-tier / 3-tier quantity discounts (`per_line` or `per_category`) with `floor`/`half_up` rounding |
| `tax_calculation` | `feature` | `pricing` | Region-based `TaxService` (`rate_bp`, `exempt_category`, `tax_on`, `half_up`/`bankers` rounding) |
| `wishlist` | `feature` | `catalog` | Per-user `WishlistService` (`add`, `remove`, `list`, `move_to_cart`, max items, duplicate policy) |
| `low_stock_alerts` | `feature` | `inventory` | Observer callbacks on `InventoryService.reserve()` (`threshold`, `once`/`every_time`, `include_zero`) |
| `product_search_filter` | `feature` | `catalog` | `InMemoryRepo.search_products()` (`substring`/`prefix`/`token`, case mode, inclusive/exclusive prices) |
| `refactor_pricing_strategy` | `refactor` | `pricing` | Extract runtime-checkable `PricingStrategy` Protocol + constructor/setter injection |
| `bugfix_family` | `bugfix` | `varies` | Exact-match defect injection + reverse patch + regression tests |

### 6 Bug Injection Defects (`veritask/bug_injector.py`)

- `merge_qty_overwrite` (`shoplite/cart.py`): `add_item` overwrites quantity instead of accumulating
- `release_off_by_one` (`shoplite/inventory.py`): `release` restores `quantity - 1`
- `stock_boundary` (`shoplite/inventory.py`): `reserve` checks `>` instead of `>=`, blocking purchase of last unit
- `remove_wrong_item` (`shoplite/cart.py`): `remove_item` pops index `0` instead of matching item
- `subtotal_ignores_qty` (`shoplite/cart.py`): `subtotal_cents` omits `* item.quantity`
- `checkout_partial_reserve` (`shoplite/orders.py`): `checkout` reserves stock without rollback on failure

---

## Verified Benchmark Evidence

Measured from a clean run of `python -m veritask run-all --count 12 --seed 42` ([summary.json](output/reports/summary.json), [report.md](output/reports/report.md)):

| Claim | Metric | Measured Result | Target |
|---|---|---|---|
| **Different** | Accepted tasks / Templates / Types | **12** tasks · **10** templates · **3** types (`feature`, `bugfix`, `refactor`) | ≥ 12 / ≥ 9 / 3 |
| **Different** | Difficulty spread | `easy=3`, `medium=6`, `hard=3` | All 3 tiers |
| **Different** | Mean pairwise TF-IDF similarity (`TASK.md`) | **0.1721** | `< 0.55` |
| **Different** | Mean Jaccard file-footprint distance | **0.8210** | `> 0.40` |
| **Different** | Unique `(template, params)` pairs | **100.0%** | `100%` |
| **Reliable** | Flake rate (5 runs × 12 tasks = 60 runs) | **0.0000** | `0.00` |
| **Reliable** | Mean AST mutation score | **0.9230** | `>= 0.75` |
| **Reliable** | Baseline solvers (`noop` vs `reference`) | **0.0%** (`0/12`) vs **100.0%** (`12/12`) | `0%` vs `100%` |
| **Reliable** | Validator sabotage self-test (`b368d96c3efc`) | Weakened tests caught by **G6** (`0.3333`) · Broken patch caught by **G3** | Both caught |
| **Repeatable** | Same-seed hash match (`seed=42`, 2 runs) | **12/12 (100.0%)** | `100%` |
| **Repeatable** | Seed sensitivity (`seed=42` vs `seed=43`) | **83.3%** different task IDs | `> 80%` |

### Generated Evidence Charts

<div align="center">
  <img src="assets/charts/distribution.png" alt="Task Distribution" width="49%"/>
  <img src="assets/charts/similarity_heatmap.png" alt="TF-IDF Cosine Similarity Heatmap" width="49%"/>
  <br/>
  <img src="assets/charts/difficulty_spread.png" alt="Difficulty Spread" width="49%"/>
  <img src="assets/charts/solver_comparison.png" alt="Solver & Gate Comparison" width="49%"/>
</div>

---

## Quick Start

```bash
# 1. Install dependencies & editable package, then run the full 12-task demo pipeline
make demo
```

Or run manually with Python:

```bash
pip install -r requirements.txt
pip install -e . --no-deps --no-build-isolation
python -m veritask run-all --count 12 --seed 42
```

Run VeriTask's own test suite (`25` unit, determinism, template 3-seed, mutation, validator sabotage, evaluator, and metrics tests):

```bash
python -m pytest -q
```

---

## CLI Reference

| Command | Description |
|---|---|
| `python -m veritask analyze --target targets/shoplite` | AST-scan repo + collect tests; saves `output/reports/profile.json` |
| `python -m veritask generate --target targets/shoplite --count 12 --seed 42 --out output/tasks` | Generate `N` deterministic tasks |
| `python -m veritask validate --all [--runs 5] [--docker]` | Run gates G1–G8; move failed tasks to `output/rejected/` |
| `python -m veritask evaluate --solver noop\|reference [--all \| --task <id>]` | Score solvers and write `output/reports/eval_<solver>.json` |
| `python -m veritask repeatability --count 12 --seed 42` | Generate twice with same seed (100% match) + alternate seed (>80% diff) |
| `python -m veritask report` | Build `output/reports/summary.json`, `report.md`, and PNG charts |
| `python -m veritask run-all --count 12 --seed 42` | Run full pipeline end-to-end and enforce invariants |
| `python -m veritask list` | List tasks with template, type, difficulty, and validation status |
| `python -m veritask show <task_id>` | Display `TASK.md` and per-gate validation timeline |

---

## Interactive Dashboard

Launch the **Light Glassmorphism Streamlit Studio**:

```bash
python -m streamlit run dashboard/app.py
```

Includes **7 interactive pages**:
1. **Overview** — KPI cards, interactive Altair gate pass-rate bars, Validator Self-Test sabotage proof, and Task Mix chart.
2. **Codebase Profiles** — Inspect any analyzed repo (`profile.json`, `peakcut_profile.json`, etc.) with live module/symbol search.
3. **Tasks** — Filterable & searchable task catalog with mutation kill-rate progress bars.
4. **Task Detail** — Tabbed inspector for `REQ-n` cards, Interface Contract, G1–G8 gate timeline, downloadable `reference.patch`, and `hidden_tests/` vs `public_tests/`.
5. **Diversity** — Interactive Altair category/template charts, interactive TF-IDF heatmap, and side-by-side `discount_codes` requirement diff.
6. **Repeatability** — Per-task Run A vs Run B SHA-256 hash comparison table.
7. **Solvers** — `noop` vs `reference` leaderboard broken down by category and difficulty.

---

## How a Task Is Born (`discount_codes` Walkthrough)

1. **Analyze**: `analyzer.py` inspects `targets/shoplite` and discovers `OrderService`, `InMemoryRepo`, and `Clock` plus 35 baseline pytest tests.
2. **Propose**: `proposer.py` checks `discount_codes` `requires:` and samples parameters with `random.Random(42)` (e.g. `kind=percent`, `value_percent=20`, `max_uses=3`, `has_expiry=true`, `case_sensitive=true`, `rounding=floor`).
3. **Specify**: `specifier.py` renders `requirements.md.j2` into `REQ-1..REQ-10` and the Interface Contract inside `TASK.md`.
4. **Materialize**: `materializer.py` creates `base_repo/`, computes `reference.patch`, renders `hidden_tests/test_discount_codes.py`, splits ~30% into `public_tests/`, and computes difficulty `hard (14.0)`.
5. **Validate**: All 8 gates pass (`0.00` flake rate across 5 runs, `1.00` mutation kill score, `0` leaks).

### Task Folder Layout (`output/tasks/<task_id>/`)

```text
output/tasks/<task_id>/
├── TASK.md                  # Solver-facing requirements + interface contract
├── task.json                # Pydantic TaskSpec metadata + F2P/P2P node IDs
├── base_repo/               # Clean starting repository snapshot (no hidden tests)
├── public_tests/            # ~30% sample tests shown to solver
├── hidden_tests/            # Complete @pytest.mark.req-tagged evaluation tests
├── reference.patch          # Deterministic unified diff solution
└── validation_report.json   # GateResults G1..G8, flake_rate, mutation_score
```

---

## Extending VeriTask

### Adding a New Template
1. Create `veritask/templates/<template_id>/template.yaml` declaring `id`, `title`, `task_type`, `category`, `requires`, `files_to_modify`, and `params`.
2. Add `requirements.md.j2` with `- REQ-n: ...` lines above `<!-- CONTRACT -->` and exact signatures below.
3. Add Jinja-parameterized solution files under `solution/` mirroring target repo paths.
4. Add Jinja-parameterized pytest files under `tests/` with `@pytest.mark.req("REQ-n")` on every test function.
5. Verify with `python -m pytest tests/test_generation.py -k <template_id>`.

### Plugging In a Custom Solver
Implement the `Solver` protocol in `veritask/solvers/base.py`:
```python
class MySolver:
    name = "my_solver"
    def solve(self, task_dir: Path, workdir: Path) -> str:
        # Read TASK.md + workdir files and return a unified diff string
        ...
```

### Pointing at Another Python Codebase
```bash
python -m veritask analyze --target path/to/your_repo
```
Templates automatically match against the target's `CodebaseProfile` (`requires: classes / functions`).

---

## Repository Structure

```text
├── README.md
├── Makefile
├── requirements.txt
├── pyproject.toml
├── .streamlit/config.toml            # Light Glassmorphism Streamlit theme
├── assets/
│   ├── veritask-banner.svg           # Animated GitHub hero banner
│   ├── veritask-architecture.svg     # Animated system architecture diagram
│   └── charts/*.png                  # Report chart snapshots
├── dashboard/
│   ├── app.py                        # 7-page Streamlit Benchmark Studio
│   └── styles.py                     # Light Glassmorphism CSS & UI components
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ASSUMPTIONS.md
│   ├── GUIDE.md
│   ├── SIMPLE_GUIDE.md
│   └── PROGRESS.md
├── targets/shoplite/                 # Sample target codebase (10 modules, 35 tests)
├── veritask/                         # Core engine (analyzer, proposer, specifier, materializer, validator, evaluator, metrics, reporter, cli, templates)
└── tests/                            # VeriTask self-tests (25 test cases)
```
