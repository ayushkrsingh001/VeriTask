"""Typer CLI entrypoint for VeriTask."""

from __future__ import annotations

import shutil
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from veritask.analyzer import analyze_codebase, save_profile
from veritask.config import (
    DEFAULT_COUNT,
    DEFAULT_REJECTED_DIR,
    DEFAULT_REPORTS_DIR,
    DEFAULT_SEED,
    DEFAULT_TARGET,
    DEFAULT_TASKS_DIR,
    FLAKE_RUNS_DEFAULT,
)
from veritask.evaluator import evaluate_tasks, get_solver
from veritask.materializer import materialize_task
from veritask.metrics import run_repeatability_check
from veritask.models import TaskSpec, ValidationReport
from veritask.proposer import propose_tasks
from veritask.reporter import generate_report
from veritask.validator import validate_task

app = typer.Typer(
    name="veritask",
    help="VeriTask: generate, validate, and evaluate coding benchmark tasks.",
    no_args_is_help=True,
)
console = Console()


@app.callback()
def main() -> None:
    """VeriTask CLI."""


@app.command()
def analyze(
    target: Path = typer.Option(DEFAULT_TARGET, "--target", help="Path to target Python repository."),
    out: Path = typer.Option(
        DEFAULT_REPORTS_DIR / "profile.json",
        "--out",
        help="Path to save CodebaseProfile JSON.",
    ),
) -> None:
    """Analyze a target codebase and print/save its CodebaseProfile."""
    profile = analyze_codebase(target)
    save_profile(profile, out)

    table = Table(title=f"Codebase Profile: {target}")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Modules", str(len(profile.modules)))
    table.add_row("Total LOC", str(profile.total_loc))
    table.add_row("Classes", ", ".join(profile.all_classes))
    table.add_row("Tests collected", str(profile.num_tests))
    table.add_row("Base SHA-256", profile.base_hash[:16] + "...")
    table.add_row("Saved to", str(out))
    console.print(table)


@app.command()
def generate(
    target: Path = typer.Option(DEFAULT_TARGET, "--target", help="Path to target Python repository."),
    count: int = typer.Option(DEFAULT_COUNT, "--count", help="Number of tasks to generate."),
    seed: int = typer.Option(DEFAULT_SEED, "--seed", help="Deterministic RNG seed."),
    out: Path = typer.Option(DEFAULT_TASKS_DIR, "--out", help="Output directory for generated tasks."),
) -> None:
    """Generate coding benchmark tasks from a codebase."""
    profile = analyze_codebase(target)
    proposals = propose_tasks(profile, count=count, seed=seed)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    table = Table(title=f"Generated {len(proposals)} Tasks (seed={seed})")
    table.add_column("Task ID", style="cyan")
    table.add_column("Template", style="magenta")
    table.add_column("Type")
    table.add_column("Category")
    table.add_column("Difficulty")
    table.add_column("F2P")

    for template, params in proposals:
        task_dir = materialize_task(
            template=template,
            params=params,
            target_dir=target,
            profile=profile,
            seed=seed,
            out_dir=out,
        )
        spec = TaskSpec.model_validate_json((task_dir / "task.json").read_text(encoding="utf-8"))
        table.add_row(
            spec.task_id,
            spec.template_id,
            spec.task_type.value,
            spec.category,
            f"{spec.difficulty.value} ({spec.difficulty_score:.1f})",
            str(len(spec.fail_to_pass)),
        )

    console.print(table)


@app.command()
def validate(
    all_tasks: bool = typer.Option(False, "--all", help="Validate all tasks in tasks-dir."),
    task: str | None = typer.Option(None, "--task", help="Validate a single task ID."),
    tasks_dir: Path = typer.Option(DEFAULT_TASKS_DIR, "--tasks-dir", help="Generated tasks directory."),
    rejected_dir: Path = typer.Option(DEFAULT_REJECTED_DIR, "--rejected-dir", help="Directory for rejected tasks."),
    runs: int = typer.Option(FLAKE_RUNS_DEFAULT, "--runs", help="Number of flake check runs (G4)."),
    docker: bool = typer.Option(False, "--docker", help="Run pytest inside Docker if available."),
) -> None:
    """Run validation gates G1-G8 on generated tasks."""
    if not all_tasks and not task:
        raise typer.BadParameter("Specify either --all or --task <id>.")

    if task:
        task_dirs = [tasks_dir / task]
    else:
        task_dirs = sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.json").exists())

    table = Table(title="Validation Results (G1-G8)")
    table.add_column("Task ID", style="cyan")
    table.add_column("Status")
    table.add_column("Flake Rate")
    table.add_column("Mutation")
    table.add_column("Failed Gates")

    rejected_count = 0
    for tdir in task_dirs:
        if not tdir.exists():
            console.print(f"[red]Task directory not found: {tdir}[/red]")
            raise typer.Exit(code=1)
        report = validate_task(tdir, flake_runs=runs, use_docker=docker, run_mutation=True)
        failed_gates = [f"{g.gate}:{g.name}" for g in report.gates if not g.passed]
        mut_str = f"{report.mutation_score:.2f}" if report.mutation_score is not None else "n/a"
        status_str = "[green]ACCEPTED[/green]" if report.passed else "[red]REJECTED[/red]"
        table.add_row(
            report.task_id,
            status_str,
            f"{report.flake_rate:.2f}",
            mut_str,
            ", ".join(failed_gates) if failed_gates else "-",
        )
        if not report.passed:
            rejected_count += 1
            dest = rejected_dir / tdir.name
            if dest.exists():
                shutil.rmtree(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(tdir), str(dest))

    console.print(table)
    console.print(f"Accepted: {len(task_dirs) - rejected_count}, Rejected: {rejected_count}")


@app.command()
def evaluate(
    solver: str = typer.Option("noop", "--solver", help="Solver to evaluate: noop, reference, or llm."),
    all_tasks: bool = typer.Option(True, "--all/--no-all", help="Evaluate all accepted tasks."),
    task: str | None = typer.Option(None, "--task", help="Evaluate a single task ID."),
    tasks_dir: Path = typer.Option(DEFAULT_TASKS_DIR, "--tasks-dir", help="Accepted tasks directory."),
    reports_dir: Path = typer.Option(DEFAULT_REPORTS_DIR, "--reports-dir", help="Reports output directory."),
    docker: bool = typer.Option(False, "--docker", help="Run evaluation inside Docker if available."),
) -> None:
    """Evaluate a solver on generated tasks and write eval_<solver>.json."""
    if task:
        task_dirs = [tasks_dir / task]
    elif all_tasks:
        task_dirs = sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.json").exists())
    else:
        raise typer.BadParameter("Specify either --all or --task <id>.")

    solver_impl = get_solver(solver)
    out_path = reports_dir / f"eval_{solver_impl.name}.json"
    summary = evaluate_tasks(task_dirs, solver_impl, out_path=out_path, use_docker=docker)

    table = Table(title=f"Evaluation: {solver_impl.name}")
    table.add_column("Task ID", style="cyan")
    table.add_column("Resolved")
    table.add_column("F2P")
    table.add_column("P2P")
    table.add_column("Score")

    for r in summary["results"]:
        res_str = "[green]PASS[/green]" if r["resolved"] else "[red]FAIL[/red]"
        table.add_row(
            r["task_id"],
            res_str,
            f"{r['f2p_passed']}/{r['f2p_total']}",
            f"{r['p2p_passed']}/{r['p2p_total']}",
            f"{r['score']:.2f}",
        )
    console.print(table)
    console.print(
        f"Resolved: {summary['resolved_count']}/{summary['total']} "
        f"({summary['resolved_rate'] * 100:.1f}%), saved to {out_path}"
    )


@app.command()
def repeatability(
    target: Path = typer.Option(DEFAULT_TARGET, "--target", help="Target repository path."),
    count: int = typer.Option(DEFAULT_COUNT, "--count", help="Number of tasks per run."),
    seed: int = typer.Option(DEFAULT_SEED, "--seed", help="Primary RNG seed."),
    other_seed: int | None = typer.Option(None, "--other-seed", help="Alternate seed for sensitivity check."),
    reports_dir: Path = typer.Option(DEFAULT_REPORTS_DIR, "--reports-dir", help="Reports output directory."),
) -> None:
    """Generate twice with the same seed and once with another seed to verify determinism."""
    import json

    result = run_repeatability_check(target, count=count, seed=seed, other_seed=other_seed)
    reports_dir.mkdir(parents=True, exist_ok=True)
    out_file = reports_dir / "repeatability.json"
    with out_file.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(result, indent=2) + "\n")

    table = Table(title=f"Repeatability Check (seed={seed} vs {result['other_seed']})")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Same-seed hash match", f"{result['matching']}/{result['total']} ({result['repeatability_rate']*100:.1f}%)")
    table.add_row("Different-seed task ID diff", f"{result['seed_sensitivity_pct']:.1f}%")
    table.add_row("Cross-run validation identical", str(result["cross_run_validation_identical"]))
    table.add_row("Saved to", str(out_file))
    console.print(table)

    if result["repeatability_rate"] < 1.0 or result["seed_sensitivity_pct"] <= 80.0:
        raise typer.Exit(code=1)


@app.command()
def report(
    tasks_dir: Path = typer.Option(DEFAULT_TASKS_DIR, "--tasks-dir", help="Accepted tasks directory."),
    rejected_dir: Path = typer.Option(DEFAULT_REJECTED_DIR, "--rejected-dir", help="Rejected tasks directory."),
    reports_dir: Path = typer.Option(DEFAULT_REPORTS_DIR, "--reports-dir", help="Reports output directory."),
) -> None:
    """Build summary.json, charts, and report.md from generated/validated outputs."""
    summary = generate_report(tasks_dir=tasks_dir, rejected_dir=rejected_dir, reports_dir=reports_dir)
    div = summary["diversity"]
    rel = summary["reliability"]
    table = Table(title="VeriTask Summary Report")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Accepted / Rejected", f"{rel['accepted_count']} / {rel['rejected_count']}")
    table.add_row("Templates / Types", f"{div['unique_templates']} / {div['unique_types']}")
    table.add_row("Flake rate", f"{rel['mean_flake_rate']:.4f}")
    table.add_row("Mean mutation score", f"{rel['mean_mutation_score']:.4f}")
    table.add_row("Mean TF-IDF similarity", f"{div['mean_tfidf_similarity']:.4f}")
    table.add_row("Mean Jaccard distance", f"{div['mean_jaccard_distance']:.4f}")
    table.add_row("Report path", str(reports_dir / "report.md"))
    console.print(table)


@app.command("run-all")
def run_all(
    target: Path = typer.Option(DEFAULT_TARGET, "--target", help="Target repository path."),
    count: int = typer.Option(DEFAULT_COUNT, "--count", help="Number of tasks to generate."),
    seed: int = typer.Option(DEFAULT_SEED, "--seed", help="Deterministic RNG seed."),
    runs: int = typer.Option(FLAKE_RUNS_DEFAULT, "--runs", help="Flake check runs per task (G4)."),
    tasks_dir: Path = typer.Option(DEFAULT_TASKS_DIR, "--tasks-dir", help="Accepted tasks directory."),
    rejected_dir: Path = typer.Option(DEFAULT_REJECTED_DIR, "--rejected-dir", help="Rejected tasks directory."),
    reports_dir: Path = typer.Option(DEFAULT_REPORTS_DIR, "--reports-dir", help="Reports output directory."),
    docker: bool = typer.Option(False, "--docker", help="Run sandbox inside Docker if available."),
) -> None:
    """Run full pipeline: analyze -> generate -> validate -> evaluate -> repeatability -> report."""
    if rejected_dir.exists():
        shutil.rmtree(rejected_dir)

    analyze(target=target, out=reports_dir / "profile.json")
    generate(target=target, count=count, seed=seed, out=tasks_dir)
    validate(
        all_tasks=True,
        task=None,
        tasks_dir=tasks_dir,
        rejected_dir=rejected_dir,
        runs=runs,
        docker=docker,
    )
    evaluate(solver="noop", all_tasks=True, task=None, tasks_dir=tasks_dir, reports_dir=reports_dir, docker=docker)
    evaluate(solver="reference", all_tasks=True, task=None, tasks_dir=tasks_dir, reports_dir=reports_dir, docker=docker)
    repeatability(target=target, count=count, seed=seed, other_seed=None, reports_dir=reports_dir)
    summary = generate_report(tasks_dir=tasks_dir, rejected_dir=rejected_dir, reports_dir=reports_dir)

    div = summary["diversity"]
    rel = summary["reliability"]
    rep = summary["repeatability"]

    invariants = [
        ("accepted_tasks >= 1", rel["accepted_count"] >= 1),
        ("flake_rate == 0.0", rel["mean_flake_rate"] == 0.0),
        ("mean_mutation_score >= 0.75", rel["mean_mutation_score"] >= 0.75),
        ("noop == 0%", rel["solvers"].get("noop", {}).get("resolved_rate") == 0.0),
        ("reference == 100%", rel["solvers"].get("reference", {}).get("resolved_rate") == 1.0),
        ("repeatability == 100%", rep.get("repeatability_rate") == 1.0),
        ("seed_sensitivity > 80%", rep.get("seed_sensitivity_pct", 0.0) > 80.0),
        ("mean_tfidf_similarity < 0.55", div["mean_tfidf_similarity"] < 0.55),
    ]
    failed_inv = [name for name, ok in invariants if not ok]
    if failed_inv:
        console.print(f"[red]Pipeline invariants failed: {failed_inv}[/red]")
        raise typer.Exit(code=1)
    console.print("[green]All VeriTask pipeline invariants passed![/green]")


@app.command("list")
def list_tasks(
    tasks_dir: Path = typer.Option(DEFAULT_TASKS_DIR, "--tasks-dir", help="Tasks directory."),
    rejected_dir: Path = typer.Option(DEFAULT_REJECTED_DIR, "--rejected-dir", help="Rejected tasks directory."),
) -> None:
    """List generated tasks and their validation status."""
    table = Table(title="VeriTask Tasks")
    table.add_column("Task ID", style="cyan")
    table.add_column("Template")
    table.add_column("Type")
    table.add_column("Difficulty")
    table.add_column("Status")

    entries: list[tuple[Path, str]] = []
    if tasks_dir.exists():
        for p in sorted(tasks_dir.iterdir()):
            if p.is_dir() and (p / "task.json").exists():
                entries.append((p, "accepted"))
    if rejected_dir.exists():
        for p in sorted(rejected_dir.iterdir()):
            if p.is_dir() and (p / "task.json").exists():
                entries.append((p, "rejected"))

    for tdir, bucket in entries:
        spec = TaskSpec.model_validate_json((tdir / "task.json").read_text(encoding="utf-8"))
        val_file = tdir / "validation_report.json"
        if val_file.exists():
            rep = ValidationReport.model_validate_json(val_file.read_text(encoding="utf-8"))
            status = "[green]accepted[/green]" if rep.passed else "[red]rejected[/red]"
        else:
            status = "[yellow]pending[/yellow]" if bucket == "accepted" else "[red]rejected[/red]"
        table.add_row(spec.task_id, spec.template_id, spec.task_type.value, spec.difficulty.value, status)

    console.print(table)


@app.command()
def show(
    task_id: str = typer.Argument(..., help="Task ID to inspect."),
    tasks_dir: Path = typer.Option(DEFAULT_TASKS_DIR, "--tasks-dir", help="Tasks directory."),
    rejected_dir: Path = typer.Option(DEFAULT_REJECTED_DIR, "--rejected-dir", help="Rejected tasks directory."),
) -> None:
    """Print TASK.md and validation summary for a task."""
    tdir = tasks_dir / task_id
    if not tdir.exists():
        tdir = rejected_dir / task_id
    if not tdir.exists():
        console.print(f"[red]Task '{task_id}' not found.[/red]")
        raise typer.Exit(code=1)

    console.print(Panel((tdir / "TASK.md").read_text(encoding="utf-8"), title=f"TASK.md ({task_id})"))
    val_file = tdir / "validation_report.json"
    if val_file.exists():
        rep = ValidationReport.model_validate_json(val_file.read_text(encoding="utf-8"))
        table = Table(title=f"Validation Gates ({'PASS' if rep.passed else 'FAIL'})")
        table.add_column("Gate")
        table.add_column("Name")
        table.add_column("Result")
        table.add_column("Details")
        for g in rep.gates:
            table.add_row(g.gate, g.name, "[green]PASS[/green]" if g.passed else "[red]FAIL[/red]", g.details)
        console.print(table)
