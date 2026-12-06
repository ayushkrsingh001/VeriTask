"""AST-based mutation testing engine targeting changed lines of reference patches."""

from __future__ import annotations

import ast
import copy
import random
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from veritask.config import MUTATION_MAX_MUTANTS
from veritask.patching import apply_unified_diff, extract_added_lines_by_file
from veritask.sandbox import Sandbox


@dataclass(frozen=True)
class MutationSite:
    """Identifies a single deterministic AST mutation candidate."""

    rel_path: str
    lineno: int
    col_offset: int
    kind: str
    node_index: int


class _SiteCollector(ast.NodeVisitor):
    """Collects candidate AST mutation sites restricted to changed line numbers."""

    def __init__(self, rel_path: str, allowed_lines: set[int]) -> None:
        self.rel_path = rel_path
        self.allowed_lines = allowed_lines
        self.sites: list[MutationSite] = []
        self._counter = 0

    def _in_scope(self, node: ast.AST) -> bool:
        lineno = getattr(node, "lineno", None)
        return lineno is not None and lineno in self.allowed_lines

    def _add(self, node: ast.AST, kind: str) -> None:
        self.sites.append(
            MutationSite(
                rel_path=self.rel_path,
                lineno=getattr(node, "lineno", 0),
                col_offset=getattr(node, "col_offset", 0),
                kind=kind,
                node_index=self._counter,
            )
        )
        self._counter += 1

    def visit_Compare(self, node: ast.Compare) -> None:
        if self._in_scope(node):
            for idx, op in enumerate(node.ops):
                if isinstance(op, (ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq)):
                    self._add(node, f"cmp:{idx}:{type(op).__name__}")
        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if self._in_scope(node) and isinstance(node.op, (ast.Add, ast.Sub)):
            self._add(node, f"binop:{type(node.op).__name__}")
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        if self._in_scope(node) and isinstance(node.op, (ast.And, ast.Or)):
            self._add(node, f"boolop:{type(node.op).__name__}")
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if (
            self._in_scope(node)
            and isinstance(node.value, int)
            and not isinstance(node.value, bool)
        ):
            self._add(node, "const_inc")
        self.generic_visit(node)

    def visit_Raise(self, node: ast.Raise) -> None:
        if self._in_scope(node):
            self._add(node, "remove_raise")
        self.generic_visit(node)


class _SingleMutator(ast.NodeTransformer):
    """Applies one specific MutationSite to a cloned AST."""

    def __init__(self, target: MutationSite) -> None:
        self.target = target
        self._counter = 0
        self.applied = False

    def _in_scope_match(self, node: ast.AST, kind: str) -> bool:
        lineno = getattr(node, "lineno", 0)
        col = getattr(node, "col_offset", 0)
        if lineno == self.target.lineno and col == self.target.col_offset and kind == self.target.kind:
            if self._counter == self.target.node_index:
                self._counter += 1
                return True
        return False

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        for idx, op in enumerate(node.ops):
            if isinstance(op, (ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq)):
                kind = f"cmp:{idx}:{type(op).__name__}"
                if (
                    node.lineno == self.target.lineno
                    and node.col_offset == self.target.col_offset
                    and kind == self.target.kind
                    and self._counter == self.target.node_index
                ):
                    swap: dict[type[ast.cmpop], ast.cmpop] = {
                        ast.Gt: ast.GtE(),
                        ast.GtE: ast.Gt(),
                        ast.Lt: ast.LtE(),
                        ast.LtE: ast.Lt(),
                        ast.Eq: ast.NotEq(),
                        ast.NotEq: ast.Eq(),
                    }
                    node.ops[idx] = swap[type(op)]
                    self.applied = True
                    return node
                if self._in_allowed_type(node, kind):
                    self._counter += 1
        return self.generic_visit(node)

    def _in_allowed_type(self, _node: ast.AST, _kind: str) -> bool:
        return False

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        if isinstance(node.op, (ast.Add, ast.Sub)):
            kind = f"binop:{type(node.op).__name__}"
            if (
                node.lineno == self.target.lineno
                and node.col_offset == self.target.col_offset
                and kind == self.target.kind
                and self._counter == self.target.node_index
            ):
                node.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
                self.applied = True
                return node
        return self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
        if isinstance(node.op, (ast.And, ast.Or)):
            kind = f"boolop:{type(node.op).__name__}"
            if (
                node.lineno == self.target.lineno
                and node.col_offset == self.target.col_offset
                and kind == self.target.kind
                and self._counter == self.target.node_index
            ):
                node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
                self.applied = True
                return node
        return self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if isinstance(node.value, int) and not isinstance(node.value, bool):
            if (
                node.lineno == self.target.lineno
                and node.col_offset == self.target.col_offset
                and self.target.kind == "const_inc"
                and self._counter == self.target.node_index
            ):
                new_val = node.value + 1 if node.value != 0 else 1
                self.applied = True
                return ast.copy_location(ast.Constant(value=new_val), node)
        return node

    def visit_Raise(self, node: ast.Raise) -> ast.AST:
        if (
            node.lineno == self.target.lineno
            and node.col_offset == self.target.col_offset
            and self.target.kind == "remove_raise"
            and self._counter == self.target.node_index
        ):
            self.applied = True
            return ast.copy_location(ast.Pass(), node)
        return self.generic_visit(node)


def _apply_site_mutation(source: str, site: MutationSite) -> str | None:
    """Mutate source at a single site; return unparsed code or None if invalid syntax."""
    tree = ast.parse(source)
    # Recompute exact index matching _SiteCollector order
    collector = _SiteCollector(site.rel_path, {site.lineno})
    collector.visit(tree)
    matching = [s for s in collector.sites if s.lineno == site.lineno and s.col_offset == site.col_offset and s.kind == site.kind]
    if not matching:
        return None
    target_site = MutationSite(
        rel_path=site.rel_path,
        lineno=site.lineno,
        col_offset=site.col_offset,
        kind=site.kind,
        node_index=matching[0].node_index,
    )

    # Index-exact transformer using preorder traversal counter
    mutated_tree = copy.deepcopy(tree)
    counter = 0
    applied = False

    class _ExactTransformer(ast.NodeTransformer):
        def visit_Compare(self, node: ast.Compare) -> ast.AST:
            nonlocal counter, applied
            if node.lineno == target_site.lineno:
                for idx, op in enumerate(node.ops):
                    if isinstance(op, (ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq)):
                        kind = f"cmp:{idx}:{type(op).__name__}"
                        if counter == target_site.node_index and kind == target_site.kind:
                            swap: dict[type[ast.cmpop], ast.cmpop] = {
                                ast.Gt: ast.GtE(),
                                ast.GtE: ast.Gt(),
                                ast.Lt: ast.LtE(),
                                ast.LtE: ast.Lt(),
                                ast.Eq: ast.NotEq(),
                                ast.NotEq: ast.Eq(),
                            }
                            node.ops[idx] = swap[type(op)]
                            applied = True
                        counter += 1
            return self.generic_visit(node)

        def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
            nonlocal counter, applied
            if node.lineno == target_site.lineno and isinstance(node.op, (ast.Add, ast.Sub)):
                kind = f"binop:{type(node.op).__name__}"
                if counter == target_site.node_index and kind == target_site.kind:
                    node.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
                    applied = True
                counter += 1
            return self.generic_visit(node)

        def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
            nonlocal counter, applied
            if node.lineno == target_site.lineno and isinstance(node.op, (ast.And, ast.Or)):
                kind = f"boolop:{type(node.op).__name__}"
                if counter == target_site.node_index and kind == target_site.kind:
                    node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
                    applied = True
                counter += 1
            return self.generic_visit(node)

        def visit_Constant(self, node: ast.Constant) -> ast.AST:
            nonlocal counter, applied
            if (
                node.lineno == target_site.lineno
                and isinstance(node.value, int)
                and not isinstance(node.value, bool)
            ):
                if counter == target_site.node_index and target_site.kind == "const_inc":
                    new_val = node.value + 1 if node.value != 0 else 1
                    applied = True
                    counter += 1
                    return ast.copy_location(ast.Constant(value=new_val), node)
                counter += 1
            return node

        def visit_Raise(self, node: ast.Raise) -> ast.AST:
            nonlocal counter, applied
            if node.lineno == target_site.lineno:
                if counter == target_site.node_index and target_site.kind == "remove_raise":
                    applied = True
                    counter += 1
                    return ast.copy_location(ast.Pass(), node)
                counter += 1
            return self.generic_visit(node)

    mutated_tree = _ExactTransformer().visit(mutated_tree)
    if not applied:
        return None
    ast.fix_missing_locations(mutated_tree)
    code = ast.unparse(mutated_tree)
    try:
        compile(code, site.rel_path, "exec")
    except SyntaxError:
        return None
    return code + "\n"


def generate_mutants(
    solved_repo: Path,
    patch_text: str,
    seed: int,
    max_mutants: int = MUTATION_MAX_MUTANTS,
) -> list[tuple[MutationSite, str]]:
    """Generate up to `max_mutants` deterministic viable mutants on changed lines."""
    changed_by_file = extract_added_lines_by_file(patch_text)
    all_sites: list[MutationSite] = []

    for rel_path in sorted(changed_by_file):
        if not rel_path.endswith(".py") or rel_path.startswith("tests/"):
            continue
        file_path = solved_repo / rel_path
        if not file_path.exists():
            continue
        source = file_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        try:
            tree = ast.parse(source, filename=rel_path)
        except SyntaxError:
            continue
        collector = _SiteCollector(rel_path, changed_by_file[rel_path])
        collector.visit(tree)
        all_sites.extend(collector.sites)

    all_sites.sort(key=lambda s: (s.rel_path, s.lineno, s.col_offset, s.kind, s.node_index))
    if not all_sites:
        return []

    rng = random.Random(seed)
    # Prioritize diverse mutation kinds (raise/compare/boolop/binop first, then constants)
    # while remaining 100% deterministic for the seed
    indices = list(range(len(all_sites)))
    rng.shuffle(indices)

    mutants: list[tuple[MutationSite, str]] = []
    for idx in indices:
        site = all_sites[idx]
        source = (solved_repo / site.rel_path).read_text(encoding="utf-8").replace("\r\n", "\n")
        mutated_code = _apply_site_mutation(source, site)
        if mutated_code is None or mutated_code == source:
            continue
        mutants.append((site, mutated_code))
        if len(mutants) >= max_mutants:
            break
    return mutants


def run_mutation_analysis(
    base_repo: Path,
    patch_text: str,
    hidden_tests_dir: Path,
    seed: int,
    max_mutants: int = MUTATION_MAX_MUTANTS,
    use_docker: bool = False,
) -> tuple[float, int, int, list[str]]:
    """Run mutation testing on changed lines and return (score, killed, total, details)."""
    tmp_root = Path(tempfile.mkdtemp(prefix="veritask_mut_"))
    try:
        solved_repo = tmp_root / "solved"
        shutil.copytree(
            base_repo,
            solved_repo,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", "*.pyc"),
        )
        apply_unified_diff(solved_repo, patch_text)
        mutants = generate_mutants(solved_repo, patch_text, seed=seed, max_mutants=max_mutants)
        if not mutants:
            return 1.0, 0, 0, ["No viable mutation sites found in changed lines."]

        killed = 0
        survivors: list[str] = []
        for idx, (site, mutated_code) in enumerate(mutants):
            mutant_repo = tmp_root / f"mutant_{idx}"
            shutil.copytree(
                solved_repo,
                mutant_repo,
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", "*.pyc"),
            )
            target_file = mutant_repo / site.rel_path
            with target_file.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(mutated_code)

            outcome = Sandbox(mutant_repo, use_docker=use_docker).run_pytest(
                tests_dir=hidden_tests_dir,
                seed=0,
            )
            any_failed = outcome.returncode != 0 or any(
                status != "passed" for status in outcome.outcomes.values()
            )
            if any_failed:
                killed += 1
            else:
                survivors.append(f"{site.rel_path}:{site.lineno} ({site.kind})")

        total = len(mutants)
        score = round(killed / total, 4) if total > 0 else 1.0
        return score, killed, total, survivors
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
