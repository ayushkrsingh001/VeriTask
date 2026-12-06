# PRD: TaskForge — A System That Creates, Tests & Validates Real-World Coding Challenges

> **Document purpose:** This is a single, complete build specification. An AI coding agent (Antigravity) should be able to read this file once and build the entire project end to end, without asking clarifying questions.

---

## 0. Instructions to the AI Coding Agent (READ FIRST)

1. **Do not stop to ask questions.** Where something is ambiguous, pick the simplest reasonable option and note it in `docs/ASSUMPTIONS.md`.
2. **Build in the milestone order in Section 19.** After each milestone, run the test suite (`pytest -q`) and fix everything until green before moving on.
3. **Default mode must work fully offline with NO API keys** (deterministic "template mode"). LLM mode (Section 17) is optional and must never be required for the demo to work.
4. **Everything must be deterministic given a seed.** No timestamps, UUIDs, or unordered iteration inside anything that is hashed.
5. **Python 3.11+.** Use type hints everywhere. Use `pydantic` v2 for data contracts.
6. At the end, run `make demo` and make sure it completes successfully and produces `output/reports/report.md`. Then fix anything that fails.
7. Write clean, commented code and a good `README.md` (Section 20).

---

## 1. Overview

**Product name:** TaskForge

**One-line pitch:** A reusable pipeline that takes an existing codebase and automatically produces realistic software-engineering tasks, each with written requirements, a working reference solution, and automated tests, then proves the tasks are valid, reliable, diverse, and repeatable.

**Why it matters:** Evaluating AI coding ability needs fresh, realistic, *verified* tasks. Hand-written benchmarks are slow to build, go stale, and get leaked into training data. TaskForge generates new, validated tasks on demand from any codebase.

### 1.1 Hackathon Deliverables → Where They Are Satisfied

| Required deliverable | How TaskForge delivers it |
|---|---|
| Pipeline that generates coding tasks from an existing codebase | Stages 1–4 (Analyze → Propose → Specify → Materialize) in Section 5 and 10 |
| Reference implementations and tests to validate each task | Every task ships with `reference.patch` + hidden tests, verified by validation gates G1–G8 (Section 13) |
| Evidence the system produces *different, reliable, repeatable* challenges | Metrics + auto-generated report (Section 14): diversity score, flake rate = 0, seed-repeatability hash check, mutation score |
| Example: "add discount codes to shopping app" | Shipped as the flagship template `discount_codes` (Section 11.1) |

---

## 2. Goals & Non-Goals

### Goals
- G-1: Generate N tasks from a codebase in one command.
- G-2: Each task = requirements doc + interface contract + hidden tests + reference solution (patch).
- G-3: Automatically validate each task in an isolated sandbox with strict gates.
- G-4: Produce quantitative evidence of diversity, reliability, repeatability.
- G-5: Include an evaluation harness so tasks can actually be used to score AI solvers (including baseline solvers that prove tasks are neither trivial nor broken).
- G-6: Provide a clean CLI and a Streamlit dashboard for demo.

### Non-Goals
- Not a full SWE-bench clone for arbitrary languages (Python only for v1).
- Not building a hosted web service or auth system.
- No GPU/ML training.

---

## 3. Personas & User Stories

| Persona | Story |
|---|---|
| **Benchmark Builder** (primary) | "I run one command against a repo and get 20 validated tasks with tests, so I can build an eval set." |
| **AI Researcher** | "I plug in my model as a solver and see a pass-rate per task category and difficulty." |
| **Hackathon Judge** | "I open the dashboard and quickly see that tasks are different, validated, and reproducible." |

User stories (acceptance in Section 19):
- US-1: As a builder, I run `taskforge generate --count 12 --seed 42` and get 12 task folders.
- US-2: As a builder, I run `taskforge validate --all` and see each task pass/fail gates with reasons.
- US-3: As a researcher, I run `taskforge evaluate --solver noop` and `--solver reference` and see 0% vs 100% resolved.
- US-4: As a judge, I run `taskforge report` and see diversity + repeatability evidence.
- US-5: As a builder, I re-run with the same seed and get byte-identical tasks (hash match).

---

## 4. Scope (MoSCoW)

**Must have**
- ShopLite sample codebase + its own passing test suite
- Codebase analyzer (AST-based)
- Template-based task generator with seeded parameter sampling (≥ 10 templates; ≥ 3 task types: feature, bugfix, refactor)
- Reference solution + hidden tests per task
- Sandboxed validator with gates G1–G8
- Evaluation harness with `noop` and `reference` solvers
- Metrics + `report.md` + charts
- CLI (Typer) and `make demo`
- Unit tests for TaskForge itself

**Should have**
- Streamlit dashboard
- Mutation testing gate (G6)
- Difficulty scoring

**Could have (stretch)**
- LLM mode for arbitrary repos (Section 17)
- Docker sandbox option
- LLM solver in the evaluator

**Won't have (v1)**
- Non-Python languages, user accounts, hosted deployment

---

## 5. System Architecture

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
              │ 5. VALIDATE  Sandbox gates G1..G8 (Section 13)             │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 6. EVALUATE  Run solvers (noop / reference / llm) → score  │
              └───────────────┬────────────────────────────────────────────┘
                              ▼
              ┌────────────────────────────────────────────────────────────┐
              │ 7. REPORT    Diversity · Reliability · Repeatability       │
              └────────────────────────────────────────────────────────────┘
```

Core idea: **template + seeded parameter sampling = infinite, different, reproducible tasks.** Each template ships its own requirement text, reference solution, and tests, all parameterized by the same sampled values, so the solution and tests are guaranteed consistent with the requirements.

---

## 6. Tech Stack

| Concern | Choice |
|---|---|
| Language | Python 3.11+ |
| CLI | `typer`, `rich` |
| Data contracts | `pydantic` v2 |
| Templating | `jinja2` (with `StrictUndefined`) |
| Config | `pyyaml` |
| Tests | `pytest`, `pytest-timeout`, `pytest-randomly`, `pytest-json-report` |
| Diversity metrics | `scikit-learn` (TF-IDF cosine), `numpy`, `pandas` |
| Charts | `matplotlib` |
| Dashboard | `streamlit` |
| Sandbox | `subprocess` + temp dirs (default); Docker optional |

`requirements.txt` must pin loose minimum versions. Provide `Makefile` targets: `install`, `test`, `demo`, `dashboard`, `clean`.

---

## 7. Repository Structure

```
taskforge/
├── README.md
├── PRD_TaskForge.md
├── Makefile
├── requirements.txt
├── pyproject.toml
├── docs/
│   ├── ASSUMPTIONS.md
│   └── ARCHITECTURE.md
├── targets/
│   └── shoplite/                     # the sample "existing codebase"
│       ├── shoplite/
│       │   ├── __init__.py
│       │   ├── app.py
│       │   ├── clock.py
│       │   ├── errors.py
│       │   ├── models.py
│       │   ├── repository.py
│       │   ├── cart.py
│       │   ├── inventory.py
│       │   ├── pricing.py
│       │   └── orders.py
│       ├── tests/
│       │   ├── conftest.py
│       │   ├── test_cart.py
│       │   ├── test_inventory.py
│       │   ├── test_pricing.py
│       │   └── test_orders.py
│       └── pyproject.toml
├── taskforge/
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── models.py                     # pydantic contracts
│   ├── hashing.py                    # stable hashing utils
│   ├── analyzer.py
│   ├── proposer.py
│   ├── specifier.py
│   ├── materializer.py
│   ├── bug_injector.py
│   ├── sandbox.py
│   ├── validator.py
│   ├── mutation.py
│   ├── difficulty.py
│   ├── evaluator.py
│   ├── solvers/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── noop.py
│   │   ├── reference.py
│   │   └── llm.py                    # optional
│   ├── metrics.py
│   ├── reporter.py
│   ├── llm/                          # optional stretch
│   │   ├── __init__.py
│   │   ├── client.py
│   │   └── generator.py
│   └── templates/                    # task templates (Section 11)
│       ├── registry.py
│       ├── discount_codes/
│       │   ├── template.yaml
│       │   ├── requirements.md.j2
│       │   ├── solution/             # jinja'd files, mirror of target paths
│       │   └── tests/test_discount_codes.py.j2
│       ├── pagination_sorting/ ...
│       ├── order_cancellation/ ...
│       ├── bulk_pricing_tiers/ ...
│       ├── tax_calculation/ ...
│       ├── wishlist/ ...
│       ├── low_stock_alerts/ ...
│       ├── product_search_filter/ ...
│       ├── refactor_pricing_strategy/ ...
│       └── bugfix_family/ ...
├── dashboard/
│   └── app.py
├── tests/                            # tests OF taskforge itself
│   ├── test_analyzer.py
│   ├── test_determinism.py
│   ├── test_generation.py
│   ├── test_validator.py
│   ├── test_mutation.py
│   ├── test_evaluator.py
│   └── test_metrics.py
└── output/                           # generated (gitignored)
    ├── tasks/<task_id>/
    └── reports/
```

---

## 8. Data Contracts (pydantic models in `taskforge/models.py`)

```python
class TaskType(str, Enum):
    FEATURE = "feature"
    BUGFIX = "bugfix"
    REFACTOR = "refactor"

class Difficulty(str, Enum):
    EASY = "easy"; MEDIUM = "medium"; HARD = "hard"

class Requirement(BaseModel):
    id: str                 # "REQ-1"
    text: str

class TaskSpec(BaseModel):
    task_id: str            # sha256(template_id + canonical(params) + base_hash)[:12]
    template_id: str
    task_type: TaskType
    title: str
    category: str           # e.g. "pricing", "inventory", "orders", "catalog"
    params: dict[str, Any]  # sampled parameters
    requirements: list[Requirement]
    interface_contract: str # markdown: exact names, signatures, exceptions
    files_to_modify: list[str]       # hints (non-binding) shown to solver
    fail_to_pass: list[str]          # pytest node ids that must go red→green
    pass_to_pass: list[str]          # existing tests that must stay green
    difficulty: Difficulty
    difficulty_score: float
    seed: int

class GateResult(BaseModel):
    gate: str               # "G1".."G8"
    name: str
    passed: bool
    details: str = ""
    duration_s: float = 0.0

class ValidationReport(BaseModel):
    task_id: str
    gates: list[GateResult]
    passed: bool            # all required gates passed
    flake_runs: int
    flake_rate: float
    mutation_score: float | None
    reference_patch_sha: str

class SolverResult(BaseModel):
    task_id: str
    solver: str
    resolved: bool          # all F2P pass AND all P2P pass
    f2p_passed: int
    f2p_total: int
    p2p_passed: int
    p2p_total: int
    score: float            # f2p_passed/f2p_total, 0 if any P2P broken
    notes: str = ""
```

### 8.1 Task folder layout (`output/tasks/<task_id>/`)

```
task.json                  # TaskSpec
TASK.md                    # what the solver sees (title, requirements, interface contract, public hints)
base_repo/                 # snapshot of codebase the solver starts from (NO hidden tests)
public_tests/              # ~30% of F2P tests, visible to solver as examples
hidden_tests/              # full F2P test file(s); NEVER shown to solver
reference.patch            # unified diff base_repo → solved repo (reference solution)
validation_report.json     # ValidationReport
```

**Anti-leak rule (gate G8):** `TASK.md` and `base_repo/` must not contain any string from the hidden tests' assertion lines, nor the reference solution file contents.

---

## 9. Target Codebase: ShopLite (build this first)

A small, realistic, in-memory shopping library. Pure Python, no framework, no network, fast tests.

### 9.1 Modules & exact public API

```python
# errors.py
class ShopError(Exception): ...
class NotFound(ShopError): ...
class InvalidQuantity(ShopError): ...
class OutOfStock(ShopError): ...
class EmptyCart(ShopError): ...

# clock.py
class Clock:                       # injectable for deterministic time
    def __init__(self, now: datetime | None = None): ...
    def now(self) -> datetime: ...
    def advance(self, **kwargs) -> None: ...   # timedelta kwargs

# models.py  (dataclasses)
Product(id: str, name: str, price_cents: int, stock: int, category: str)
CartItem(product_id: str, quantity: int)
Cart(id: str, items: list[CartItem] = [])
OrderLine(product_id: str, quantity: int, unit_price_cents: int)
Order(id: str, cart_id: str, lines: list[OrderLine], subtotal_cents: int,
      discount_cents: int, tax_cents: int, total_cents: int,
      status: str,               # "PLACED" | "CANCELLED"
      created_at: datetime)

# repository.py
class InMemoryRepo:
    products: dict[str, Product]; carts: dict[str, Cart]; orders: dict[str, Order]
    def add_product(self, p: Product) -> None
    def get_product(self, product_id: str) -> Product        # raises NotFound
    def list_products(self) -> list[Product]                  # insertion order
    def save_cart(self, c: Cart) -> None
    def get_cart(self, cart_id: str) -> Cart                  # raises NotFound
    def save_order(self, o: Order) -> None
    def get_order(self, order_id: str) -> Order               # raises NotFound
    def next_id(self, prefix: str) -> str                     # "cart-1", "order-1" (counter-based, deterministic)

# cart.py
class CartService:
    def __init__(self, repo): ...
    def create_cart(self) -> Cart
    def add_item(self, cart_id, product_id, quantity) -> Cart   # qty<=0→InvalidQuantity; merges same product; unknown product→NotFound
    def remove_item(self, cart_id, product_id) -> Cart
    def subtotal_cents(self, cart_id) -> int

# inventory.py
class InventoryService:
    def __init__(self, repo): ...
    def available(self, product_id) -> int
    def reserve(self, product_id, quantity) -> None   # raises OutOfStock
    def release(self, product_id, quantity) -> None

# pricing.py
class PricingService:
    def line_total_cents(self, unit_price_cents: int, quantity: int) -> int
    def subtotal_cents(self, lines: list[OrderLine]) -> int

# orders.py
class OrderService:
    def __init__(self, repo, inventory, pricing, clock): ...
    def checkout(self, cart_id) -> Order     # EmptyCart if no items; reserves stock; discount=0, tax=0 in base; status PLACED
    def get(self, order_id) -> Order

# app.py
@dataclass
class App: repo; clock; cart; inventory; pricing; orders
def build_app(clock: Clock | None = None) -> App
```

### 9.2 ShopLite test suite requirements
- `conftest.py` provides fixtures: `app` (fresh `build_app(Clock(datetime(2025,1,1)))`) and `seeded_app` (with 5 products: two in category "books", two in "toys", one in "food", varied prices/stock).
- ≥ 30 tests covering cart add/merge/remove/invalid qty, inventory reserve/release/out-of-stock, pricing, checkout success/empty/out-of-stock.
- **All must pass** at baseline. This is the `pass_to_pass` pool (gate G1).

---

## 10. Pipeline Stage Specifications

### 10.1 Analyzer (`analyzer.py`)
Input: target repo path. Output: `CodebaseProfile` JSON:
- list of modules, classes, public functions with signatures (via `ast`)
- LOC per file, number of tests, test node ids (collect via `pytest --collect-only -q`)
- import graph (module → modules)
- "extension points": classes with public methods (candidates for features)
- `base_hash` = sha256 over sorted (relative path, file bytes) of all `.py` files in target

Templates declare `requires:` (e.g. classes `OrderService`, `InMemoryRepo`) in `template.yaml`; the analyzer profile is used to check a template is **applicable** to the codebase (skip otherwise). This is what makes it "generated from an existing codebase".

### 10.2 Proposer (`proposer.py`)
- Uses `random.Random(seed)` — never global random.
- Selects `count` tasks round-robin over applicable templates (sorted by id) so the first pass covers every template before repeating, then samples each template's parameters from its declared domains in `template.yaml`.
- **Dedup:** reject a (template, params) pair whose canonical JSON was already chosen. Re-sample up to 50 times.
- Returns list of `(template_id, params)`.

### 10.3 Specifier (`specifier.py`)
- Renders `requirements.md.j2` with params → splits into `Requirement(id="REQ-n")`.
- Renders interface contract (part of the same template, delimited by `<!-- CONTRACT -->`).
- Builds `TASK.md`.

### 10.4 Materializer (`materializer.py`)
- Copy target → `base_repo/` (for bugfix tasks: apply bug injection, Section 12).
- Render `solution/` files (Jinja with params) → overlay onto a temp copy → compute `reference.patch` using `difflib.unified_diff` (sorted file order, `\n` line endings, no timestamps).
- Render hidden test file(s). Tag tests with `@pytest.mark.req("REQ-n")`.
- Split F2P tests: tests whose function name ends with `_public` marker or by deterministic rule (every 3rd test, sorted) go to `public_tests/`.
- Compute F2P / P2P lists by running the sandbox (G2/G3 produce these) — but templates also declare expected counts, checked in gate.

### 10.5 Sandbox (`sandbox.py`)
```python
class Sandbox:
    def __init__(self, repo_dir: Path, timeout_s: int = 60): ...
    def run_pytest(self, tests_dir: Path | None, extra_args: list[str] = [], seed: int = 0) -> PytestOutcome
```
- Copies the repo into `tempfile.mkdtemp()`; never mutates originals.
- Runs `python -m pytest -p no:cacheprovider -q --json-report --json-report-file=...` with `PYTHONHASHSEED=<seed>`, `-p randomly -p "randomly_seed=<seed>"`, `--timeout=30`.
- Clean env (only PATH, PYTHONHASHSEED, PYTHONPATH). Best-effort no-network (don't pass proxy env vars).
- Returns per-test outcomes: `dict[nodeid, "passed"|"failed"|"error"]` + stdout tail.
- Hard subprocess timeout; on timeout → all remaining marked error.
- Optional `--docker` flag: if Docker present, run the same command in `python:3.11-slim` with `--network none`. Skip gracefully if unavailable.

### 10.6 Validator (`validator.py`)
Runs gates G1–G8 (Section 13) and writes `validation_report.json`. A task is **accepted** only if all *required* gates pass. Rejected tasks are kept in `output/rejected/` with the report (useful evidence that validation really filters).

### 10.7 Evaluator (`evaluator.py`) + Solvers
```python
class Solver(Protocol):
    name: str
    def solve(self, task_dir: Path, workdir: Path) -> str:   # returns unified diff text
```
- `noop` → returns empty patch (must score 0 on every task).
- `reference` → returns `reference.patch` (must score 100% on every task).
- `llm` (optional) → sends `TASK.md` + base_repo file contents to an LLM and parses a patch/full files back.

Evaluation flow per task: copy `base_repo` → apply patch (via `git apply` if available, else Python fallback) → add `hidden_tests/` → run sandbox → compute `SolverResult`. Aggregate into `output/reports/eval_<solver>.json`.

### 10.8 Difficulty (`difficulty.py`)
```
score = 0.04*solution_loc + 0.5*files_touched + 0.4*num_requirements
        + 0.15*num_f2p_tests + 0.8*num_param_branches_active
easy: score < 5 · medium: 5–9 · hard: > 9
```
(`num_param_branches_active` = number of optional param features switched on, e.g. expiry, max_uses, min_subtotal.) Tune thresholds so the demo set of 12 tasks has all three levels.

---

## 11. Task Template Catalog

### 11.0 Template package format

`template.yaml`:
```yaml
id: discount_codes
title: "Add discount code support to checkout"
task_type: feature
category: pricing
requires:
  classes: [OrderService, InMemoryRepo, Clock]
files_to_modify: [shoplite/orders.py, shoplite/repository.py, shoplite/app.py, shoplite/errors.py]
new_files: [shoplite/discounts.py]
params:
  kind:            {choices: [percent, fixed]}
  value_percent:   {choices: [5, 10, 15, 20, 25]}          # used if kind=percent
  value_fixed:     {choices: [500, 1000, 1500]}            # used if kind=fixed (cents)
  min_subtotal:    {choices: [0, 2000, 5000]}
  max_uses:        {choices: [null, 1, 3]}
  has_expiry:      {choices: [true, false]}
  case_sensitive:  {choices: [true, false]}
  rounding:        {choices: [floor, half_up]}             # percent only
expected_f2p_min: 8
```
All templates MUST follow: requirement text, solution files, and tests are rendered from the **same** params. Jinja environment: `StrictUndefined`, `trim_blocks`, `lstrip_blocks`.

### 11.1 FLAGSHIP — `discount_codes` (feature, pricing) — WORKED EXAMPLE

**Requirements (rendered from params; example for kind=percent, value=10, min_subtotal=2000, max_uses=3, has_expiry=true, case_sensitive=false, rounding=floor):**

- REQ-1: Shop admins can create a discount code via `app.discounts.create_code(...)`.
- REQ-2: `checkout(cart_id, discount_code=None)` accepts an optional code; with no code, behavior is identical to today (discount 0).
- REQ-3: A *percent* code of 10% reduces the subtotal by `floor(subtotal * 10 / 100)` cents; stored in `Order.discount_cents`; `Order.total_cents = subtotal - discount + tax` (tax stays 0).
- REQ-4: Code lookup is case-insensitive. *(or case-sensitive, per param)*
- REQ-5: Codes require a minimum subtotal of 2000 cents; below this, checkout raises `InvalidDiscount("min_subtotal")`.
- REQ-6: A code may be used at most 3 times across orders; the 4th use raises `InvalidDiscount("exhausted")`. A failed checkout must NOT consume a use.
- REQ-7: Expired codes (now ≥ `expires_at`, using the injected `Clock`) raise `InvalidDiscount("expired")`.
- REQ-8: Unknown code raises `InvalidDiscount("unknown")`.
- REQ-9: Discount never exceeds the subtotal (total never negative).
- REQ-10: If checkout fails for ANY reason (invalid code, out of stock), no stock is reserved and no use is consumed (atomicity).

**Interface contract (exact):**
```python
# shoplite/errors.py
class InvalidDiscount(ShopError):
    def __init__(self, reason: str): self.reason = reason   # one of: unknown, expired, exhausted, min_subtotal

# shoplite/discounts.py
class DiscountService:
    def __init__(self, repo, clock): ...
    def create_code(self, code: str, kind: str, value: int,
                    min_subtotal_cents: int = 0, max_uses: int | None = None,
                    expires_at: datetime | None = None) -> None
    # kind: "percent" (value = whole percent) or "fixed" (value = cents)

# shoplite/app.py  -> App gains attribute: discounts
# shoplite/orders.py
OrderService.checkout(self, cart_id: str, discount_code: str | None = None) -> Order
```

**Reference solution (what the template's `solution/` files implement):**
- New `shoplite/discounts.py` with `DiscountCode` dataclass + `DiscountService` (`create_code`, `validate_and_price(code, subtotal) -> (discount_cents, code_obj)`, `consume(code_obj)`).
- `InMemoryRepo` gains `discount_codes: dict[str, DiscountCode]` and `uses: dict[str,int]`.
- `OrderService.checkout` order of operations: (1) cart non-empty, (2) compute subtotal, (3) validate discount, (4) check/reserve stock for all lines with rollback on failure, (5) consume discount use, (6) save order.
- Jinja branches on `kind`, `rounding`, `case_sensitive`, `max_uses is not none`, `has_expiry`, `min_subtotal > 0`.

**Hidden tests (≥ 8, each `@pytest.mark.req("REQ-n")`):** happy path discount amount; no-code unchanged; case handling; min subtotal boundary (exactly equal passes, one below fails); max-uses boundary + failed checkout doesn't consume; expiry boundary using `app.clock.advance`; unknown code; discount capped at subtotal (fixed code larger than subtotal); atomicity (out-of-stock with valid code leaves stock + uses unchanged); rounding edge case (subtotal chosen so floor vs half_up differ).

### 11.2 Other templates (implement ALL; each with ≥ 6 hidden tests and 2–3 param axes)

| id | type | category | What the task asks | Param axes (examples) | Key test ideas |
|---|---|---|---|---|---|
| `pagination_sorting` | feature | catalog | `list_products_page(page, page_size, sort_by, order)` returning items + total + total_pages | sort_by∈{price,name,stock}, default_page_size∈{5,10,20}, max_page_size∈{50,100}, tie_breaker∈{id,name} | out-of-range page, stable ordering with ties, page_size clamp, invalid sort_by error |
| `order_cancellation` | feature | orders | `OrderService.cancel(order_id)` restocks inventory, sets status CANCELLED | window_minutes∈{30,60,1440}, restock∈{full,none_if_perishable}, idempotent∈{true,false} | cancel after window, double-cancel behavior, stock restored exactly once, unknown order |
| `bulk_pricing_tiers` | feature | pricing | Quantity-tier unit prices per product | tiers∈{2-tier,3-tier}, tier_basis∈{per_line,per_category}, rounding∈{floor,half_up} | boundaries at tier thresholds, mixed carts, interaction with checkout subtotal |
| `tax_calculation` | feature | pricing | Region-based tax added at checkout (`Order.tax_cents`) | rate_bp∈{500,800,1000,1250}, rounding∈{half_up,bankers}, tax_on∈{subtotal,after_discount}, exempt_category∈{books,food,none} | rounding edge (…5 cents), exempt categories, total = subtotal − discount + tax |
| `wishlist` | feature | catalog | Per-user wishlist add/remove/list/move-to-cart | max_items∈{5,10,25}, duplicates∈{reject,ignore}, move_removes∈{true,false} | limit boundary, duplicate policy, move-to-cart stock check |
| `low_stock_alerts` | feature | inventory | Callback/observer fired when stock falls ≤ threshold after reserve | threshold∈{1,3,5}, fire∈{once,every_time}, include_zero∈{true,false} | fires exactly at threshold, no fire on release, once-vs-every semantics |
| `product_search_filter` | feature | catalog | `search_products(query, category, min_price, max_price)` | match∈{substring,prefix,token}, case∈{sensitive,insensitive}, price_inclusive∈{true,false} | boundary prices, empty query, combined filters, ordering stability |
| `refactor_pricing_strategy` | refactor | pricing | Extract pricing into a `PricingStrategy` protocol (+ `FlatPricing`) with injectable strategy, behavior unchanged | strategy_name∈{FlatPricing,StandardPricing}, inject_via∈{constructor,setter} | new interface exists; **all old tests still pass (P2P)**; custom strategy is honored by `OrderService` |
| `bugfix_family` | bugfix | varies | One of the injected bugs from Section 12 | bug_id ∈ catalog | regression test fails on buggy base, passes after fix |

For every template the agent must write: `template.yaml`, `requirements.md.j2`, `solution/*.j2`, `tests/*.j2`, and a unit test in `tests/test_generation.py` that renders it with 3 different seeds and runs full validation.

---

## 12. Bug Injection Catalog (`bug_injector.py`, used by `bugfix_family`)

Each entry = `(bug_id, file, find, replace, symptom_description, regression_tests)`. Injection is a simple exact-string replacement on the clean base (assert it matches exactly once; error otherwise). The **reference solution is the reverse patch**. Requirements describe the *symptom*, not the cause.

| bug_id | Injected defect | Symptom shown to solver |
|---|---|---|
| `merge_qty_overwrite` | `add_item` overwrites quantity instead of adding when product already in cart | "Adding the same product twice doesn't accumulate" |
| `release_off_by_one` | `release` adds `quantity - 1` | "Cancelling/releasing stock restores one fewer unit" |
| `stock_boundary` | `reserve` uses `>` instead of `>=` so last unit can't be bought | "Cannot buy the last item in stock" |
| `remove_wrong_item` | `remove_item` removes by index 0 | "Removing an item deletes the wrong line" |
| `subtotal_ignores_qty` | subtotal sums unit prices w/o multiplying quantity | "Cart total is wrong for quantity > 1" |
| `checkout_partial_reserve` | checkout reserves lines one by one without rollback on failure | "Failed checkout still leaves some stock reserved" |

Seed picks the bug; each bug task has ≥ 3 regression tests (F2P), and all existing tests that the bug does not break remain P2P. (If a bug breaks existing tests, those are included in F2P as well — compute dynamically in G2.)

---

## 13. Validation Gates

| Gate | Name | Required | Check |
|---|---|---|---|
| **G1** | Baseline green | ✅ | `base_repo` existing tests: all pass (feature/refactor); for bugfix, only tests *unrelated* to bug must pass. Records P2P set. |
| **G2** | Fail-before | ✅ | Hidden tests on unmodified `base_repo`: **every F2P test fails/errors**. A task whose tests already pass is rejected (trivial). |
| **G3** | Pass-after (reference) | ✅ | Apply `reference.patch`: **all F2P pass AND all P2P pass**. |
| **G4** | Stability / flake check | ✅ | Run G3 **5 times** with different `PYTHONHASHSEED` + random test order; outcome vectors must be identical. `flake_rate = differing_runs / runs` must be 0. |
| **G5** | Requirement coverage | ✅ | Every `REQ-n` appears in ≥ 1 test marker; every test has ≥ 1 marker. |
| **G6** | Mutation sensitivity | ✅ (threshold) | Generate ≤ 12 mutants of the *changed lines* of the reference solution (operators: `>`↔`>=`, `<`↔`<=`, `+`↔`-`, `==`↔`!=`, `and`↔`or`, constant ±1, remove `raise`). Hidden tests must kill ≥ **70%**. Report `mutation_score`. Equivalent/unviable (syntax-error) mutants excluded from denominator. |
| **G7** | Non-trivial | ✅ | `noop` solver fails task (resolved = False). Optional: a "naive" solver (adds empty stubs only) fails too. |
| **G8** | No leakage | ✅ | `TASK.md` + `base_repo/` + `public_tests/` contain no hidden-test assertion lines and no reference-solution source lines (compare normalized line sets, ignore lines < 12 chars). |

Implementation notes:
- Mutation (`mutation.py`) uses `ast.NodeTransformer`; mutate only AST nodes whose line numbers are in the added/changed lines of `reference.patch`. Deterministic: sort candidate mutation sites, pick with seeded RNG.
- Every gate returns `GateResult` with human-readable `details` on failure (e.g., list of tests that unexpectedly passed in G2).

---

## 14. Evidence Metrics (`metrics.py`, `reporter.py`)

The report must contain **numbers and charts** proving the three claims.

### 14.1 Different (diversity)
- **Template/category/type distribution** (bar charts).
- **Text diversity:** TF-IDF cosine similarity matrix over `TASK.md` texts. Report mean pairwise similarity (target < 0.55) and a heatmap.
- **Code-footprint diversity:** Jaccard distance of `files_touched` sets between tasks (target mean > 0.4).
- **Parameter uniqueness:** % of tasks with unique `(template, params)` = 100%.
- **Difficulty spread:** counts of easy/medium/hard.
- **Same template, different params:** show 2 tasks from the `discount_codes` template side-by-side with a diff of their requirements (proves intra-template variety).

### 14.2 Reliable
- Gate pass rates per gate (table).
- **Flake rate = 0.0** across all accepted tasks × 5 runs.
- Mean mutation score (target ≥ 0.75).
- `noop` solver resolved rate = **0%**; `reference` solver resolved rate = **100%**.
- Count of rejected candidates and why (shows validation actually filters bad tasks). Include an intentional **"sabotage" self-test**: take one accepted task, weaken its tests (delete an assertion) and show gate G6 catches it; break its reference patch and show G3 catches it. Put results in report under "Validator self-test".

### 14.3 Repeatable
- **Seed repeatability:** run generation twice with the same seed into two folders; compare per-task `task_id`, `TASK.md` sha256, `reference.patch` sha256, hidden-tests sha256. Report `repeatability = matching/total` (must be 100%).
- **Seed sensitivity:** run with a different seed; report % of task ids that differ (must be > 80%).
- **Cross-run validation stability:** validate twice; verdicts identical.

### 14.4 Output files
- `output/reports/summary.json` (all metrics)
- `output/reports/report.md` (human-readable; embeds PNG charts)
- `output/reports/charts/*.png`
- `output/reports/eval_noop.json`, `eval_reference.json`, (optional `eval_llm.json`)

---

## 15. CLI Specification (`taskforge/cli.py`, Typer, installed as `taskforge`)

```
taskforge analyze   --target targets/shoplite                       # prints + saves CodebaseProfile
taskforge generate  --target targets/shoplite --count 12 --seed 42 --out output/tasks
taskforge validate  --all | --task <id>  [--runs 5] [--docker]       # runs gates, writes reports, moves rejects to output/rejected
taskforge evaluate  --solver noop|reference|llm  [--all | --task <id>]
taskforge repeatability --count 12 --seed 42                         # generates twice, compares hashes
taskforge report                                                      # builds report.md + charts + summary.json
taskforge run-all   --count 12 --seed 42                              # generate → validate → evaluate(noop, reference) → repeatability → report
taskforge list                                                        # table of tasks: id, template, type, difficulty, status
taskforge show <task_id>                                              # prints TASK.md + validation summary
```

- Use `rich` tables/progress bars; exit code non-zero if any accepted-task invariant fails in `run-all`.
- `Makefile`: `make demo` = `pip install -r requirements.txt && taskforge run-all --count 12 --seed 42`.

---

## 16. Dashboard (`dashboard/app.py`, Streamlit) — Should-have

Pages (sidebar radio):
1. **Overview** — KPI cards: tasks generated / accepted / rejected, flake rate, mean mutation score, noop vs reference resolved %, repeatability %.
2. **Tasks** — filterable table (type, category, difficulty, status).
3. **Task Detail** — selectbox of task: shows requirements, interface contract, reference patch (syntax-highlighted diff), hidden tests, gate timeline (✅/❌ per gate with details).
4. **Diversity** — charts + similarity heatmap + side-by-side same-template comparison.
5. **Repeatability** — table of hash comparisons (run A vs run B) with green/red.
6. **Solvers** — leaderboard of solvers (noop, reference, llm if present) by resolved %, per category and difficulty.

Dashboard reads only from `output/` JSON files. Show friendly "run `taskforge run-all` first" message if missing.

---

## 17. LLM Mode (Stretch — implement only after everything else is green)

Goal: support **arbitrary** Python repos (not only ShopLite) using an LLM to propose tasks, while reusing the same validation gates.

- `taskforge/llm/client.py`: `LLMClient.complete(system, prompt) -> str`; providers selected by env: `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`; if none set → raise a clear error (never crash other modes).
- `taskforge generate --mode llm --target <path>`:
  1. Analyzer profile → prompt LLM to propose K feature/bugfix ideas as JSON (validated against a pydantic schema; retry on invalid JSON up to 3×).
  2. For each idea: LLM writes requirements + interface contract, reference solution (full file contents), and pytest tests.
  3. Run gates G1–G8. If a gate fails, feed the failure `details` back to the LLM for a fix, max 3 repair loops. Else reject.
- Cache all LLM responses in `output/llm_cache/` keyed by hash of prompt for repeatability. Temperature 0.
- Mark all LLM-mode tasks `"generator": "llm"` in `task.json`; report must separate template vs LLM acceptance rates.

---

## 18. Tests for TaskForge Itself (`tests/`)

Minimum required:
- `test_analyzer.py` — profile finds `OrderService`, `checkout`, correct test count, stable `base_hash`.
- `test_determinism.py` — same seed ⇒ identical task ids and file hashes; different seed ⇒ different.
- `test_generation.py` — every template renders under 3 seeds with no Jinja errors; tasks pass full validation.
- `test_validator.py` — gate unit tests incl. sabotage cases: (a) tests that already pass → G2 fails; (b) broken reference → G3 fails; (c) flaky test (uses `random`) → G4 fails; (d) weak tests → G6 fails; (e) leaked hidden test in TASK.md → G8 fails.
- `test_mutation.py` — mutator produces valid, deterministic mutants.
- `test_evaluator.py` — noop = 0%, reference = 100% on a small generated set.
- `test_metrics.py` — similarity & Jaccard computations on known inputs.

`pytest -q` at repo root must pass (target tests excluded from root collection via `testpaths = ["tests"]`).

---

## 19. Milestones & Definition of Done

| # | Milestone | Done when |
|---|---|---|
| M1 | Scaffold: structure, `pyproject`, `requirements`, `Makefile`, models, hashing | `pip install -r requirements.txt` works; imports OK |
| M2 | ShopLite + its test suite | `pytest targets/shoplite` ≥ 30 tests green |
| M3 | Analyzer + sandbox | `taskforge analyze` prints profile; sandbox runs ShopLite tests and returns per-test outcomes |
| M4 | Template engine + `discount_codes` end to end (generate → validate G1–G5, G7, G8) | one task generates and passes gates |
| M5 | Remaining 9 templates + bug injector | all templates generate under 3 seeds and pass gates |
| M6 | Mutation gate (G6) + flake gate (G4) + difficulty scoring | gates in `validate`; difficulty spread has easy/medium/hard |
| M7 | Evaluator + noop/reference solvers | noop 0%, reference 100% |
| M8 | Metrics + reporter + repeatability + validator self-test | `taskforge run-all` produces `report.md` with all Section 14 evidence |
| M9 | Dashboard | `streamlit run dashboard/app.py` shows all pages |
| M10 | Polish: README, docs, `make demo`, full test pass | clean-clone demo works |
| M11 | (Stretch) LLM mode | `--mode llm` works if key present, otherwise clear message |

**Final acceptance checklist:**
- [ ] `make demo` succeeds from a clean environment, offline.
- [ ] ≥ 12 accepted tasks across ≥ 9 templates and all 3 task types.
- [ ] Every accepted task has: `TASK.md`, `reference.patch`, `hidden_tests/`, `validation_report.json`.
- [ ] Flake rate = 0; mean mutation score ≥ 0.75; noop = 0%; reference = 100%.
- [ ] Repeatability = 100% for same seed; > 80% different for another seed.
- [ ] Mean pairwise TF-IDF similarity < 0.55.
- [ ] `pytest -q` green; no hidden-test leakage (G8).
- [ ] Report + (optionally) dashboard viewable.

---

## 20. README Requirements

`README.md` must contain: project pitch; architecture diagram (copy Section 5); quick start (`make demo`); command reference; "How a task is born" walkthrough using `discount_codes`; explanation of each gate; how to add a new template (step-by-step, ≤ 10 lines); how to point TaskForge at a different codebase; limitations and future work; sample report screenshots/embeds.

---

## 21. Non-Functional Requirements

- **Performance:** `run-all --count 12` finishes in < 10 minutes on a laptop; individual sandbox run ≤ 60 s.
- **Determinism:** zero use of `datetime.now()`, `uuid`, unseeded `random` in generation/hashing paths (ShopLite uses `Clock` and counter IDs for this reason).
- **Safety:** all generated code runs only inside the sandbox temp dir; never `exec` generated code in the main process.
- **Portability:** Windows/macOS/Linux; use `pathlib`; don't rely on `git` (provide Python patch apply fallback).
- **Code quality:** type hints, docstrings on public functions, `ruff`-clean if available.

---

## 22. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Template tests don't match requirement text | Single source of params; G5 requirement-coverage gate; per-template unit test with 3 seeds |
| Flaky tests | Injected `Clock`, counter IDs, random-order + hash-seed runs (G4) |
| Weak tests that accept wrong solutions | Mutation gate G6 + validator self-test |
| Hidden tests too coupled to one solution | Mandatory interface contract section with exact signatures/exceptions; test only via public API |
| Time overrun | Strict milestone order; LLM mode and dashboard are optional |

---

## 23. 3-Minute Demo Script (for the hackathon)

1. `taskforge analyze` — "TaskForge reads the codebase."
2. `taskforge generate --count 12 --seed 42` — "12 different tasks, from features to bug fixes to refactors."
3. `taskforge show <discount task id>` — requirements + contract (the discount-codes example from the problem statement).
4. `taskforge validate --all` — gates turning green; show one rejected candidate and why.
5. `taskforge evaluate --solver noop` then `--solver reference` — 0% vs 100%.
6. `taskforge repeatability` — same seed ⇒ identical hashes; new seed ⇒ new tasks.
7. Open dashboard → Diversity + Repeatability pages. Close with the report numbers.

*End of PRD.*
