"""Protocol definition for benchmark task solvers."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class Solver(Protocol):
    """Protocol implemented by all VeriTask evaluation solvers."""

    name: str

    def solve(self, task_dir: Path, workdir: Path) -> str:
        """Produce a unified diff patch solving the task in workdir."""
        ...
