"""Task materializer: renders base_repo, reference.patch, tests, and TASK.md."""

from __future__ import annotations

import ast
import shutil
import tempfile
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from veritask.bug_injector import get_bug_spec, inject_bug
from veritask.difficulty import compute_difficulty
from veritask.hashing import compute_task_id
from veritask.models import CodebaseProfile, TaskSpec, TaskType
from veritask.patching import compute_unified_diff
from veritask.sandbox import Sandbox
from veritask.specifier import build_task_markdown, render_requirements_and_contract
from veritask.templates.registry import TemplateSpec


def _copy_repo_clean(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", "*.pyc", "*.egg-info"),
    )


def _render_jinja_tree(src_dir: Path, dst_dir: Path, context: dict[str, Any]) -> None:
    if not src_dir.exists():
        return
    env = Environment(
        loader=FileSystemLoader(str(src_dir)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    for item in sorted(src_dir.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(src_dir)
        rel_posix = rel.as_posix()
        if item.suffix == ".j2":
            out_rel = rel.with_suffix("")
            rendered = env.get_template(rel_posix).render(**context)
            out_file = dst_dir / out_rel
            out_file.parent.mkdir(parents=True, exist_ok=True)
            with out_file.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(rendered.rstrip("\n") + "\n")
        else:
            out_file = dst_dir / rel
            out_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, out_file)


def split_public_tests(hidden_test_file: Path, public_test_file: Path) -> list[str]:
    """Extract ~30% of test functions into public_tests/ while preserving header/imports."""
    source = hidden_test_file.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = source.splitlines(keepends=True)
    tree = ast.parse(source, filename=str(hidden_test_file))

    test_nodes: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            test_nodes.append(node)

    if not test_nodes:
        public_test_file.parent.mkdir(parents=True, exist_ok=True)
        with public_test_file.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(source)
        return []

    first_test_start = min(
        [d.lineno for d in test_nodes[0].decorator_list] + [test_nodes[0].lineno]
    )
    header = "".join(lines[: first_test_start - 1]).rstrip() + "\n\n"

    explicit_public = [n for n in test_nodes if n.name.endswith("_public")]
    if explicit_public:
        chosen = explicit_public
    else:
        sorted_by_name = sorted(test_nodes, key=lambda n: n.name)
        chosen_names = {n.name for idx, n in enumerate(sorted_by_name) if idx % 3 == 0}
        chosen = [n for n in test_nodes if n.name in chosen_names]

    selected_blocks: list[str] = []
    for node in chosen:
        start_line = min([d.lineno for d in node.decorator_list] + [node.lineno])
        end_line = node.end_lineno or node.lineno
        block = "".join(lines[start_line - 1 : end_line]).rstrip()
        selected_blocks.append(block)

    public_test_file.parent.mkdir(parents=True, exist_ok=True)
    with public_test_file.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(header + "\n\n".join(selected_blocks) + "\n")

    return [n.name for n in chosen]


def materialize_task(
    template: TemplateSpec,
    params: dict[str, Any],
    target_dir: Path,
    profile: CodebaseProfile,
    seed: int,
    out_dir: Path,
) -> Path:
    """Materialize a single task directory under out_dir/<task_id>."""
    target_path = Path(target_dir).resolve()
    task_id = compute_task_id(template.id, params, profile.base_hash)
    task_dir = Path(out_dir) / task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)

    base_repo = task_dir / "base_repo"
    _copy_repo_clean(target_path, base_repo)

    render_ctx: dict[str, Any] = dict(params)
    render_ctx["template"] = template
    effective_category = template.category
    effective_title = template.title
    effective_files = list(template.files_to_modify)

    if template.task_type == TaskType.BUGFIX:
        bug_spec = inject_bug(base_repo, str(params["bug_id"]))
        render_ctx["bug"] = bug_spec
        effective_category = bug_spec.category
        effective_title = bug_spec.title
        effective_files = [bug_spec.file_path]

    # Build solved_repo in temp dir to compute unified reference.patch and collect F2P node IDs
    tmp_solved_root = Path(tempfile.mkdtemp(prefix="veritask_sol_"))
    try:
        solved_repo = tmp_solved_root / "solved"
        if template.task_type == TaskType.BUGFIX:
            _copy_repo_clean(target_path, solved_repo)
        else:
            _copy_repo_clean(base_repo, solved_repo)
            _render_jinja_tree(template.template_dir / "solution", solved_repo, render_ctx)
        patch_text = compute_unified_diff(base_repo, solved_repo)

        patch_path = task_dir / "reference.patch"
        with patch_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(patch_text)

        hidden_tests_dir = task_dir / "hidden_tests"
        _render_jinja_tree(template.template_dir / "tests", hidden_tests_dir, render_ctx)

        public_tests_dir = task_dir / "public_tests"
        for hidden_file in sorted(hidden_tests_dir.glob("test_*.py")):
            split_public_tests(hidden_file, public_tests_dir / hidden_file.name)

        # Collect individual F2P test node IDs from solved_repo (no ImportError collection failure)
        solved_outcome = Sandbox(solved_repo).run_pytest(tests_dir=hidden_tests_dir, seed=seed)
        f2p_nodes = sorted(
            n for n in solved_outcome.outcomes.keys() if not n.startswith(("collector::", "__"))
        )
        if not f2p_nodes:
            f2p_nodes = sorted(solved_outcome.outcomes.keys())
    finally:
        shutil.rmtree(tmp_solved_root, ignore_errors=True)

    # Determine P2P baseline tests from base_repo
    baseline_outcome = Sandbox(base_repo).run_pytest(tests_dir=None, seed=seed)
    p2p_nodes: list[str] = []
    if template.task_type == TaskType.BUGFIX:
        for node_id, status in sorted(baseline_outcome.outcomes.items()):
            if status == "passed":
                p2p_nodes.append(node_id)
            else:
                f2p_nodes.append(node_id)
        f2p_nodes = sorted(set(f2p_nodes))
    else:
        p2p_nodes = sorted(baseline_outcome.outcomes.keys())

    # Render requirements & contract
    effective_template = template.model_copy(
        update={
            "title": effective_title,
            "category": effective_category,
            "files_to_modify": effective_files,
        }
    )
    requirements, interface_contract = render_requirements_and_contract(effective_template, render_ctx)

    diff_score, diff_tier = compute_difficulty(
        patch_text=patch_text,
        num_requirements=len(requirements),
        num_f2p_tests=len(f2p_nodes),
        template_id=template.id,
        params=params,
    )

    task_md = build_task_markdown(
        task_id=task_id,
        template=effective_template,
        requirements=requirements,
        interface_contract=interface_contract,
        difficulty=diff_tier,
        difficulty_score=diff_score,
    )
    with (task_dir / "TASK.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(task_md)

    spec = TaskSpec(
        task_id=task_id,
        template_id=template.id,
        task_type=template.task_type,
        title=effective_title,
        category=effective_category,
        params=params,
        requirements=requirements,
        interface_contract=interface_contract,
        files_to_modify=sorted(set(effective_files + template.new_files)),
        fail_to_pass=f2p_nodes,
        pass_to_pass=p2p_nodes,
        difficulty=diff_tier,
        difficulty_score=diff_score,
        seed=seed,
        generator="template",
    )
    with (task_dir / "task.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(spec.model_dump_json(indent=2) + "\n")

    return task_dir
