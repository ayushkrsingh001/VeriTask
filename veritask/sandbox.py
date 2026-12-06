"""Isolated subprocess sandbox for running pytest safely and deterministically."""

from __future__ import annotations

import json
import os
import shutil
import site
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from veritask.config import PYTEST_TEST_TIMEOUT_S, SANDBOX_TIMEOUT_S
from veritask.models import PytestOutcome


class Sandbox:
    """Runs pytest in a clean temporary copy of a repository with deterministic seeds."""

    def __init__(
        self,
        repo_dir: Path,
        timeout_s: int = SANDBOX_TIMEOUT_S,
        use_docker: bool = False,
    ) -> None:
        """Initialize Sandbox pointing at a repository snapshot."""
        self.repo_dir = Path(repo_dir).resolve()
        self.timeout_s = timeout_s
        self.use_docker = use_docker

    def run_pytest(
        self,
        tests_dir: Path | None = None,
        extra_args: list[str] | None = None,
        seed: int = 0,
    ) -> PytestOutcome:
        """Copy repo_dir to a temp directory, optionally mount tests_dir, and run pytest."""
        extra_args = list(extra_args or [])
        tmp_root = Path(tempfile.mkdtemp(prefix="veritask_sbx_"))
        tmp_repo = tmp_root / "repo"
        report_file = tmp_root / "pytest_report.json"

        start = time.monotonic()
        try:
            shutil.copytree(
                self.repo_dir,
                tmp_repo,
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", "*.pyc"),
            )

            target_test_paths: list[str] = []
            if tests_dir is not None:
                tests_src = Path(tests_dir).resolve()
                mounted_tests = tmp_repo / "hidden_tests"
                mounted_tests.mkdir(parents=True, exist_ok=True)
                for py_file in sorted(tests_src.glob("*.py")):
                    shutil.copy2(py_file, mounted_tests / py_file.name)
                repo_conftest = tmp_repo / "tests" / "conftest.py"
                if repo_conftest.exists() and not (mounted_tests / "conftest.py").exists():
                    shutil.copy2(repo_conftest, mounted_tests / "conftest.py")
                target_test_paths = ["hidden_tests"]
            elif not any(not a.startswith("-") for a in extra_args):
                if (tmp_repo / "tests").exists():
                    target_test_paths = ["tests"]
                else:
                    target_test_paths = ["."]

            if self.use_docker and shutil.which("docker") is not None:
                return self._run_in_docker(tmp_repo, report_file, target_test_paths, extra_args, seed, start)

            return self._run_in_subprocess(tmp_repo, report_file, target_test_paths, extra_args, seed, start)
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)

    def _build_env(self, tmp_repo: Path, seed: int) -> dict[str, str]:
        python_paths = [str(tmp_repo)]
        user_site = site.getusersitepackages()
        if user_site:
            python_paths.append(user_site)
        env: dict[str, str] = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONHASHSEED": str(seed),
            "PYTHONPATH": os.pathsep.join(python_paths),
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
        for sys_var in ("SYSTEMROOT", "TEMP", "TMP", "COMSPEC", "PATHEXT", "APPDATA", "USERPROFILE", "HOME"):
            if sys_var in os.environ:
                env[sys_var] = os.environ[sys_var]
        return env

    def _build_pytest_args(
        self,
        report_file: Path,
        target_test_paths: list[str],
        extra_args: list[str],
        seed: int,
    ) -> list[str]:
        cmd = [
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-p",
            "pytest_randomly",
            "-p",
            "pytest_timeout",
            "-p",
            "pytest_jsonreport",
            "-q",
            "--json-report",
            f"--json-report-file={report_file}",
            f"--randomly-seed={seed}",
            f"--timeout={PYTEST_TEST_TIMEOUT_S}",
        ]
        # Avoid passing duplicate test paths if caller already supplied them in extra_args
        has_positional = any(not a.startswith("-") for a in extra_args)
        if not has_positional:
            cmd.extend(target_test_paths)
        cmd.extend(extra_args)
        return cmd

    def _run_in_subprocess(
        self,
        tmp_repo: Path,
        report_file: Path,
        target_test_paths: list[str],
        extra_args: list[str],
        seed: int,
        start: float,
    ) -> PytestOutcome:
        cmd = [sys.executable] + self._build_pytest_args(report_file, target_test_paths, extra_args, seed)
        env = self._build_env(tmp_repo, seed)
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(tmp_repo),
                env=env,
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
            )
            duration = time.monotonic() - start
            return self._parse_report(report_file, proc.returncode, proc.stdout + "\n" + proc.stderr, False, duration)
        except subprocess.TimeoutExpired as exc:
            duration = time.monotonic() - start
            stdout_tail = ((exc.stdout or b"") if isinstance(exc.stdout, bytes) else (exc.stdout or ""))
            if isinstance(stdout_tail, bytes):
                stdout_tail = stdout_tail.decode("utf-8", errors="replace")
            outcome = self._parse_report(report_file, 124, str(stdout_tail), True, duration)
            for k in list(outcome.outcomes):
                if outcome.outcomes[k] not in ("passed", "failed", "error"):
                    outcome.outcomes[k] = "error"
            if not outcome.outcomes:
                outcome.outcomes["__session__"] = "error"
            return outcome

    def _run_in_docker(
        self,
        tmp_repo: Path,
        report_file: Path,
        target_test_paths: list[str],
        extra_args: list[str],
        seed: int,
        start: float,
    ) -> PytestOutcome:
        container_report = Path("/work_report.json")
        pytest_args = self._build_pytest_args(container_report, target_test_paths, extra_args, seed)
        cmd = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "-e",
            f"PYTHONHASHSEED={seed}",
            "-e",
            "PYTHONPATH=/workspace",
            "-v",
            f"{tmp_repo}:/workspace",
            "-w",
            "/workspace",
            "python:3.11-slim",
            "python",
            *pytest_args,
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
            )
            duration = time.monotonic() - start
            # Fall back to local subprocess if image isn't available locally
            if proc.returncode != 0 and "Unable to find image" in proc.stderr:
                return self._run_in_subprocess(tmp_repo, report_file, target_test_paths, extra_args, seed, start)
            return self._parse_report(report_file, proc.returncode, proc.stdout + "\n" + proc.stderr, False, duration)
        except (subprocess.TimeoutExpired, OSError):
            return self._run_in_subprocess(tmp_repo, report_file, target_test_paths, extra_args, seed, start)

    def _parse_report(
        self,
        report_file: Path,
        returncode: int,
        output_text: str,
        timed_out: bool,
        duration_s: float,
    ) -> PytestOutcome:
        outcomes: dict[str, str] = {}
        if report_file.exists():
            try:
                data = json.loads(report_file.read_text(encoding="utf-8"))
                for test_entry in data.get("tests", []):
                    nodeid = str(test_entry.get("nodeid", "")).replace("\\", "/")
                    raw_outcome = str(test_entry.get("outcome", "error"))
                    if raw_outcome == "passed":
                        outcomes[nodeid] = "passed"
                    elif raw_outcome == "failed":
                        outcomes[nodeid] = "failed"
                    else:
                        outcomes[nodeid] = "error"
                for collector in data.get("collectors", []):
                    if collector.get("outcome") == "failed":
                        nodeid = str(collector.get("nodeid", "__collector__")).replace("\\", "/")
                        outcomes[f"collector::{nodeid}"] = "error"
            except (json.JSONDecodeError, OSError):
                pass

        if not outcomes and returncode != 0:
            outcomes["__session__"] = "error"

        tail_lines = output_text.strip().splitlines()[-30:]
        return PytestOutcome(
            returncode=returncode,
            outcomes=dict(sorted(outcomes.items())),
            stdout_tail="\n".join(tail_lines),
            timed_out=timed_out,
            duration_s=round(duration_s, 4),
        )
