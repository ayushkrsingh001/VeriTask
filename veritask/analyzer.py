"""AST-based codebase analyzer and pytest test collector."""

from __future__ import annotations

import ast
import os
import site
import subprocess
import sys
from pathlib import Path

from veritask.hashing import sha256_dir
from veritask.models import ClassInfo, CodebaseProfile, FunctionInfo, ModuleInfo


def _format_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Format a Python function/method AST signature cleanly."""
    args = node.args
    parts: list[str] = []

    num_pos_defaults = len(args.defaults)
    pos_args = list(args.posonlyargs) + list(args.args)
    first_default_idx = len(pos_args) - num_pos_defaults

    for idx, arg in enumerate(pos_args):
        ann = f": {ast.unparse(arg.annotation)}" if arg.annotation is not None else ""
        default_idx = idx - first_default_idx
        default = f" = {ast.unparse(args.defaults[default_idx])}" if default_idx >= 0 else ""
        parts.append(f"{arg.arg}{ann}{default}")
        if args.posonlyargs and idx == len(args.posonlyargs) - 1:
            parts.append("/")

    if args.vararg is not None:
        ann = f": {ast.unparse(args.vararg.annotation)}" if args.vararg.annotation is not None else ""
        parts.append(f"*{args.vararg.arg}{ann}")
    elif args.kwonlyargs:
        parts.append("*")

    for kw_arg, kw_def in zip(args.kwonlyargs, args.kw_defaults):
        ann = f": {ast.unparse(kw_arg.annotation)}" if kw_arg.annotation is not None else ""
        default = f" = {ast.unparse(kw_def)}" if kw_def is not None else ""
        parts.append(f"{kw_arg.arg}{ann}{default}")

    if args.kwarg is not None:
        ann = f": {ast.unparse(args.kwarg.annotation)}" if args.kwarg.annotation is not None else ""
        parts.append(f"**{args.kwarg.arg}{ann}")

    ret = f" -> {ast.unparse(node.returns)}" if node.returns is not None else ""
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return f"{prefix} {node.name}({', '.join(parts)}){ret}"


def _path_to_module_name(rel_path: Path) -> str:
    parts = list(rel_path.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else rel_path.stem


def _collect_pytest_node_ids(target_dir: Path) -> list[str]:
    """Collect existing pytest test node IDs in target_dir deterministically."""
    tests_dir = target_dir / "tests"
    if not tests_dir.exists():
        return []

    python_paths = [str(target_dir.resolve())]
    user_site = site.getusersitepackages()
    if user_site:
        python_paths.append(user_site)

    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": os.pathsep.join(python_paths),
        "PYTHONHASHSEED": "0",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    }
    for sys_var in ("SYSTEMROOT", "TEMP", "TMP", "COMSPEC", "APPDATA", "USERPROFILE", "HOME"):
        if sys_var in os.environ:
            env[sys_var] = os.environ[sys_var]

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "no:randomly",
        "tests",
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(target_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    node_ids: list[str] = []
    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if "::" in line and not line.startswith(("=", "-", "<")):
            node_ids.append(line.replace("\\", "/"))
    return sorted(set(node_ids))


def analyze_codebase(target_dir: Path) -> CodebaseProfile:
    """Analyze a Python repository using AST and pytest test collection."""
    target = Path(target_dir).resolve()
    if not target.exists():
        raise FileNotFoundError(f"Target repository not found: {target}")

    ignore_dirs = {"__pycache__", ".pytest_cache", ".git", ".venv", "venv", "build", "dist"}
    py_files: list[Path] = []
    for path in target.rglob("*.py"):
        rel = path.relative_to(target)
        if any(part in ignore_dirs or part.endswith(".egg-info") for part in rel.parts):
            continue
        if "tests" in rel.parts:
            continue
        py_files.append(path)

    py_files.sort(key=lambda p: p.relative_to(target).as_posix())

    modules: list[ModuleInfo] = []
    import_graph: dict[str, list[str]] = {}
    extension_points: dict[str, list[str]] = {}
    all_classes: set[str] = set()
    all_functions: set[str] = set()
    total_loc = 0

    for py_file in py_files:
        rel = py_file.relative_to(target)
        rel_posix = rel.as_posix()
        mod_name = _path_to_module_name(rel)
        source = py_file.read_text(encoding="utf-8")
        loc = len(source.splitlines())
        total_loc += loc
        tree = ast.parse(source, filename=rel_posix)

        classes: list[ClassInfo] = []
        functions: list[FunctionInfo] = []
        imports: set[str] = set()

        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    functions.append(
                        FunctionInfo(
                            name=node.name,
                            signature=_format_signature(node),
                            lineno=node.lineno,
                        )
                    )
                    all_functions.add(node.name)
            elif isinstance(node, ast.ClassDef):
                methods: list[FunctionInfo] = []
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if not item.name.startswith("_") or item.name == "__init__":
                            methods.append(
                                FunctionInfo(
                                    name=item.name,
                                    signature=_format_signature(item),
                                    lineno=item.lineno,
                                )
                            )
                classes.append(ClassInfo(name=node.name, methods=methods, lineno=node.lineno))
                all_classes.add(node.name)
                public_methods = [m.name for m in methods if not m.name.startswith("_")]
                if public_methods:
                    extension_points[node.name] = public_methods

        sorted_imports = sorted(imports)
        import_graph[mod_name] = sorted_imports
        modules.append(
            ModuleInfo(
                path=rel_posix,
                module_name=mod_name,
                loc=loc,
                classes=classes,
                functions=functions,
                imports=sorted_imports,
            )
        )

    test_node_ids = _collect_pytest_node_ids(target)
    base_hash = sha256_dir(target, extensions=(".py",))

    return CodebaseProfile(
        target_path=target.as_posix(),
        base_hash=base_hash,
        modules=modules,
        total_loc=total_loc,
        num_tests=len(test_node_ids),
        test_node_ids=test_node_ids,
        import_graph=import_graph,
        extension_points=dict(sorted(extension_points.items())),
        all_classes=sorted(all_classes),
        all_functions=sorted(all_functions),
    )


def save_profile(profile: CodebaseProfile, out_path: Path) -> None:
    """Write a CodebaseProfile JSON file deterministically."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(profile.model_dump_json(indent=2) + "\n")
