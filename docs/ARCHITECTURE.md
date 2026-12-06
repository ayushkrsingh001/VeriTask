# VeriTask Architecture

## Pipeline Stages

1. **Analyze (`veritask/analyzer.py`)**: Scans a Python repository using `ast` to extract modules, classes, public method signatures, import graph, extension points, and collects existing baseline test node IDs via `pytest --collect-only`. Computes a deterministic `base_hash` across sorted `.py` file bytes.
2. **Propose (`veritask/proposer.py`)**: Filters templates in `veritask/templates/` whose `requires:` constraints are satisfied by the `CodebaseProfile`. Uses a seeded `random.Random(seed)` to select templates round-robin and sample unique `(template_id, params)` configurations.
3. **Specify (`veritask/specifier.py`)**: Renders `requirements.md.j2` via Jinja2 (`StrictUndefined`) from the exact sampled `params`, splits numbered `REQ-n` items from the `<!-- CONTRACT -->` interface contract, and builds solver-facing `TASK.md`.
4. **Materialize (`veritask/materializer.py` & `veritask/bug_injector.py`)**:
   - Copies target repo to `base_repo/` (applying exact-match defect injection for `bugfix` tasks).
   - Renders `solution/*.j2` onto a temporary copy (or clean target for `bugfix`) and computes `reference.patch` with `difflib.unified_diff`.
   - Renders `tests/*.j2` into `hidden_tests/`, extracts ~30% into `public_tests/` via AST splitting, collects F2P/P2P node IDs, and computes difficulty score (`veritask/difficulty.py`).
5. **Validate (`veritask/validator.py` & `veritask/mutation.py`)**: Runs gates G1–G8 in isolated `Sandbox` temp directories (`veritask/sandbox.py`), moving rejected tasks to `output/rejected/`.
6. **Evaluate (`veritask/evaluator.py` & `veritask/solvers/`)**: Applies solver patches via `veritask/patching.py` onto clean `base_repo/` copies and scores F2P + P2P tests (`noop` and `reference`).
7. **Report (`veritask/metrics.py` & `veritask/reporter.py`)**: Computes TF-IDF similarity, Jaccard code-footprint distance, gate pass rates, repeatability hashes, and validator sabotage self-tests, emitting `summary.json`, `report.md`, and PNG charts.
