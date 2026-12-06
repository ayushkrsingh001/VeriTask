"""No-op baseline solver that returns an empty patch."""

from __future__ import annotations

from pathlib import Path


class NoopSolver:
    """Baseline solver that makes no changes (expected 0% resolved)."""

    name: str = "noop"

    def solve(self, task_dir: Path, workdir: Path) -> str:
        """Return an empty unified diff."""
        return ""
