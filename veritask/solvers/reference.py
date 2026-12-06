"""Oracle reference solver that applies reference.patch."""

from __future__ import annotations

from pathlib import Path


class ReferenceSolver:
    """Reference solver that returns the task's reference.patch (expected 100% resolved)."""

    name: str = "reference"

    def solve(self, task_dir: Path, workdir: Path) -> str:
        """Return the task's stored reference.patch text."""
        return (task_dir / "reference.patch").read_text(encoding="utf-8")
