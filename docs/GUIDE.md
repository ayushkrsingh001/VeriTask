# VeriTask — Complete Project Guide (Kya Hai, Kyun Hai, Kaise Kaam Karta Hai & Use Kaise Karein)

---

## 1. Yeh Project Kya Hai? (What is VeriTask?)

**VeriTask** ek **automated coding-benchmark generator, validator, aur evaluator** pipeline hai.

Yeh kisi bhi existing Python codebase (default sample: `targets/shoplite`) ko scan karke automatically realistic software-engineering coding challenges generate karta hai — **100% offline** aur **bina kisi API key** ke.

Har generated task folder (`output/tasks/<task_id>/`) me 7 complete artifacts bante hain:

| File / Folder | Purpose |
|---|---|
| `TASK.md` | Solver ke liye written requirements (`REQ-1`, `REQ-2`, ...) aur exact **Interface Contract** |
| `task.json` | Machine-readable specification (`TaskSpec`: task ID, template, parameters, difficulty, F2P/P2P lists) |
| `base_repo/` | Starting repository snapshot jahan se solver kaam shuru karta hai (`bugfix` tasks me isme defect inject hota hai) |
| `public_tests/` | ~30% example pytest tests jo solver ko sample ke roop me dikhaye jaate hain |
| `hidden_tests/` | Complete evaluation test suite (solver se hidden rehta hai) |
| `reference.patch` | Working reference solution ka unified diff |
| `validation_report.json` | Gates G1–G8 ka pass/fail record, flake rate, aur mutation score |

---

## 2. Yeh Kyun Banaya Gaya Hai? (Why VeriTask Exists)

AI coding agents ko reliably evaluate karne ke liye fresh aur verified coding tasks chahiye hote hain, lekin manual benchmark creation me 3 major problems aati hain:

1. **Slow & Manual:** Har challenge ke requirements, reference patch, aur edge-case tests haath se likhna time-consuming hota hai.
2. **Stale & Leaked Data:** Purane static benchmarks training data me leak ho jaate hain.
3. **Unverified / Weak Tests:** Aksar benchmark tests ya toh trivial hote hain, ya flaky hote hain, ya weak assertions ki wajah se galat code ko bhi pass kar dete hain.

**VeriTask** **seeded parameter sampling + Jinja2 templates + sandboxed validation gates** use karke 3 quantitative proofs deliver karta hai (measured from `python -m veritask run-all --count 12 --seed 42`):

- **Different (Diversity):**
  - `12` accepted tasks across **10 templates** aur **all 3 task types** (`feature`, `bugfix`, `refactor`)
  - Difficulty spread: `easy=3`, `medium=6`, `hard=3`
  - Mean pairwise TF-IDF text similarity: `0.1721` (target `< 0.55`)
  - Mean Jaccard code-footprint distance: `0.8210` (target `> 0.40`)
  - Parameter uniqueness: `100.0%`
- **Reliable (Validation & Solvers):**
  - All 8 gates (`G1`–`G8`) pass rate: `100.0%` (`12/12` accepted, `0` rejected)
  - Flake rate across 5 seeded runs per task: `0.0000`
  - Mean AST mutation score: `0.9230` (target `>= 0.75`)
  - `noop` solver resolved rate: `0.0%` (`0/12`) vs `reference` solver resolved rate: `100.0%` (`12/12`)
  - **Validator Self-Test (Sabotage Checks on `b368d96c3efc`):** Weakened tests caught by `G6` (`True`, mutation score dropped to `0.3333` with `4/12` killed); broken reference patch caught by `G3` (`True`)
- **Repeatable (Determinism):**
  - Same-seed (`seed=42`) hash match across `task_id`, `TASK.md`, `reference.patch`, `hidden_tests/`: `12/12` (`100.0%`)
  - Different-seed (`seed=42` vs `seed=43`) task ID difference: `83.3%` (target `> 80%`)
  - Cross-run validation stability: `True`

---

## 3. Yeh Kaise Kaam Karta Hai? (7-Stage Architecture)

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
              │ 6. EVALUATE  Run solvers (noop / reference) -> score       │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 7. REPORT    Diversity · Reliability · Repeatability       │
              └────────────────────────────────────────────────────────────┘
```

### Stage-by-Stage Details

1. **Analyze (`veritask/analyzer.py`):**
   - Python `ast` se target repo ke saare non-test `.py` files scan karke `ModuleInfo`, `ClassInfo`, `FunctionInfo`, `import_graph`, aur `extension_points` nikalta hai.
   - `pytest --collect-only -q` se existing tests collect karta hai (`targets/shoplite` me 35 baseline tests).
   - Sorted `.py` file bytes par deterministic `base_hash` (SHA-256) calculate karta hai aur `CodebaseProfile` save karta hai.
2. **Propose (`veritask/proposer.py` & `veritask/templates/registry.py`):**
   - Har template ke `template.yaml` me declared `requires:` (`classes`, `functions`) ko `CodebaseProfile` se match karke applicable templates filter karta hai.
   - `random.Random(seed)` se round-robin order me templates pick karke unique `(template_id, params)` pairs sample karta hai.
3. **Specify (`veritask/specifier.py`):**
   - Jinja2 (`StrictUndefined`, `trim_blocks`, `lstrip_blocks`) se `requirements.md.j2` render karta hai.
   - `<!-- CONTRACT -->` marker par split karke numbered `Requirement(id="REQ-n")` items aur `interface_contract` extract karta hai aur `TASK.md` likhta hai.
4. **Materialize (`veritask/materializer.py`, `veritask/bug_injector.py`, `veritask/difficulty.py`):**
   - `task_id = sha256(template_id + canonical_json(params) + base_hash)[:12]` compute karta hai.
   - `base_repo/` copy banata hai (agar `task_type == "bugfix"` ho toh `inject_bug()` exact string defect inject karta hai).
   - Temporary `solved` copy par `solution/*.j2` render karke pure-Python `compute_unified_diff()` (`veritask/patching.py`) se `reference.patch` generate karta hai.
   - `hidden_tests/` render karta hai aur AST splitter se ~30% tests `public_tests/` me extract karta hai.
   - Sandbox runs se `fail_to_pass` aur `pass_to_pass` node IDs collect karta hai aur `compute_difficulty()` se `easy` (`< 5`), `medium` (`5–9`), ya `hard` (`> 9`) score assign karta hai.
5. **Validate (`veritask/validator.py`, `veritask/mutation.py`, `veritask/sandbox.py`):**
   - Har run ek clean temporary copy me isolated subprocess (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `pytest_randomly`, `pytest_timeout`, `pytest_jsonreport`, no proxy env vars; optional `--docker`) me chalta hai.
   - Gates G1–G8 verify karta hai; koi bhi gate fail hone par task `output/rejected/<task_id>/` me move ho jaata hai.
6. **Evaluate (`veritask/evaluator.py`, `veritask/solvers/`):**
   - `NoopSolver` (empty patch) aur `ReferenceSolver` (`reference.patch`) ya custom `Solver` ko clean `base_repo/` par apply karke F2P + P2P tests score karta hai (`output/reports/eval_<solver>.json`).
7. **Report & Dashboard (`veritask/metrics.py`, `veritask/reporter.py`, `dashboard/app.py`):**
   - TF-IDF cosine similarity (`scikit-learn`), Jaccard distance, gate pass rates, repeatability hash comparison, aur sabotage self-tests run karke `output/reports/summary.json`, `output/reports/report.md`, aur 4 PNG charts (`distribution.png`, `similarity_heatmap.png`, `difficulty_spread.png`, `solver_comparison.png`) generate karta hai.

---

## 4. Validation Gates (G1–G8)

| Gate | Name | Check |
|---|---|---|
| **G1** | `baseline_green` | `base_repo/` ke existing tests pass hone chahiye (`bugfix` me unrelated `pass_to_pass` tests pass honge) |
| **G2** | `fail_before` | Unmodified `base_repo/` par har `fail_to_pass` test fail/error hona chahiye (trivial tasks reject) |
| **G3** | `pass_after_reference` | `reference.patch` apply karne par saare F2P aur saare P2P tests pass hone chahiye |
| **G4** | `stability_flake` | G3 ko 5 baar alag `PYTHONHASHSEED` aur `--randomly-seed` par run karta hai; `flake_rate` `0.0` hona chahiye |
| **G5** | `requirement_coverage` | Har `REQ-n` kam se kam 1 `@pytest.mark.req("REQ-n")` test me covered ho aur har test tagged ho |
| **G6** | `mutation_sensitivity` | `reference.patch` ki changed lines par `<= 12` AST mutants generate karta hai; `>= 70%` killed hone chahiye |
| **G7** | `non_trivial` | `noop` solver task ko resolve nahi kar sakta (`resolved = False`) |
| **G8** | `no_leakage` | `TASK.md`, `base_repo/`, aur `public_tests/` me hidden-only assertion lines ya solution body lines leak nahi honi chahiye |

---

## 5. Included Templates & Bug Catalog

### 10 Task Templates (`veritask/templates/`)

| Template ID | Type | Category | What It Generates |
|---|---|---|---|
| `discount_codes` | `feature` | `pricing` | Checkout promo codes (`percent`/`fixed`, `min_subtotal`, `max_uses`, `expiry`, case sensitivity, rounding) |
| `pagination_sorting` | `feature` | `catalog` | `InMemoryRepo.list_products_page()` with `page_size` clamping, sorting, and deterministic tie-breakers |
| `order_cancellation` | `feature` | `orders` | `OrderService.cancel()` with expiry window, perishable restock policy, and idempotency |
| `bulk_pricing_tiers` | `feature` | `pricing` | 2-tier / 3-tier quantity discounts (`per_line` or `per_category`) with `floor`/`half_up` rounding |
| `tax_calculation` | `feature` | `pricing` | Region-based `TaxService` (`rate_bp`, `exempt_category`, `tax_on`, `half_up`/`bankers` rounding) |
| `wishlist` | `feature` | `catalog` | Per-user `WishlistService` (`add`, `remove`, `list`, `move_to_cart`, max items, duplicate policy) |
| `low_stock_alerts` | `feature` | `inventory` | Observer callbacks on `InventoryService.reserve()` (`threshold`, `once`/`every_time`, `include_zero`) |
| `product_search_filter` | `feature` | `catalog` | `InMemoryRepo.search_products()` (`substring`/`prefix`/`token`, case mode, inclusive/exclusive prices) |
| `refactor_pricing_strategy` | `refactor` | `pricing` | Extract runtime-checkable `PricingStrategy` Protocol + constructor/setter injection |
| `bugfix_family` | `bugfix` | `varies` | Exact-match defect injection + reverse patch + regression tests |

### 6 Bug Injection Catalog Entries (`veritask/bug_injector.py`)

- `merge_qty_overwrite` (`shoplite/cart.py`): `add_item` overwrites quantity instead of accumulating
- `release_off_by_one` (`shoplite/inventory.py`): `release` restores `quantity - 1`
- `stock_boundary` (`shoplite/inventory.py`): `reserve` checks `>` instead of `>=`, blocking purchase of last unit
- `remove_wrong_item` (`shoplite/cart.py`): `remove_item` pops index `0` instead of matching item
- `subtotal_ignores_qty` (`shoplite/cart.py`): `subtotal_cents` omits `* item.quantity`
- `checkout_partial_reserve` (`shoplite/orders.py`): `checkout` reserves stock without rollback on failure

---

## 6. Folder Structure

```text
├── README.md
├── PRD_VeriTask.md
├── Makefile
├── requirements.txt
├── pyproject.toml
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ASSUMPTIONS.md
│   ├── GUIDE.md
│   └── PROGRESS.md
├── targets/shoplite/               # Sample target codebase + 35 baseline tests
├── veritask/                      # Core package (analyzer, proposer, specifier, materializer, validator, evaluator, metrics, reporter, cli, templates)
├── dashboard/app.py                # 6-page Streamlit explorer
├── tests/                          # VeriTask self-tests (25 test cases)
└── output/                         # Generated tasks, rejected tasks, eval JSONs, reports & charts
```

---

## 7. Aap Ise Kaise Use Kar Sakte Ho? (Practical Usage Guide)

### A. Installation (First-Time Setup)

```bash
pip install -r requirements.txt
pip install -e . --no-deps --no-build-isolation
```

### B. Poora Demo Ek Command Me Chalana

```bash
python -m veritask run-all --count 12 --seed 42
```

*(Ya Makefile se: `make demo`)*

Yeh command sequentially `analyze` -> `generate` -> `validate` (5 flake runs + mutation) -> `evaluate (noop & reference)` -> `repeatability` -> `report` chalata hai aur saare invariants pass na hone par non-zero exit code deta hai.

### C. Streamlit Dashboard Dekhna

```bash
python -m streamlit run dashboard/app.py
```

Browser me `http://localhost:8501` par 6 interactive pages open hote hain:
1. **Overview**: Key KPIs, gate pass rates, aur validator self-test summary.
2. **Tasks**: Type, category, difficulty, aur status filters ke saath task table.
3. **Task Detail**: Task select karke `REQ-n` requirements, interface contract, `reference.patch`, hidden tests, aur ✅/❌ gate timeline.
4. **Diversity**: Distribution charts, TF-IDF similarity heatmap, aur `discount_codes` ka side-by-side parameter diff.
5. **Repeatability**: Run A vs Run B SHA-256 hash comparison table.
6. **Solvers**: `noop` vs `reference` leaderboard by category & difficulty.

### D. Individual CLI Commands

```bash
# 1. Target codebase scan karna
python -m veritask analyze --target targets/shoplite

# 2. Custom seed aur count ke saath tasks generate karna
python -m veritask generate --target targets/shoplite --count 12 --seed 99 --out output/tasks

# 3. Generated tasks list karna
python -m veritask list

# 4. Kisi ek task ki complete details & gate status dekhna
python -m veritask show b368d96c3efc

# 5. Sabhi tasks ko gates G1-G8 se validate karna
python -m veritask validate --all --runs 5

# 6. Solvers run karna
python -m veritask evaluate --solver noop --all
python -m veritask evaluate --solver reference --all

# 7. Determinism & seed sensitivity check karna
python -m veritask repeatability --count 12 --seed 42

# 8. Report & charts rebuild karna
python -m veritask report

# 9. VeriTask ke unit & integration tests chalana
python -m pytest -q
```

### E. Apna Custom Solver, Naya Template, ya Doosra Repo Connect Karna

- **Custom AI Solver Plug-in:** `veritask/solvers/base.py` ke `Solver` protocol (`solve(self, task_dir: Path, workdir: Path) -> str`) ko implement karke `evaluate_task()` me pass karo.
- **Naya Template Add Karna:** `veritask/templates/<new_id>/` me `template.yaml`, `requirements.md.j2`, `solution/*.j2`, aur `tests/*.j2` (har test par `@pytest.mark.req("REQ-n")`) add karo.
- **Doosre Python Repo Par Run Karna:** `--target path/to/your_repo` pass karo; VeriTask automatically sirf wahi templates select karega jinki `requires:` classes us codebase me match hoti hain.
