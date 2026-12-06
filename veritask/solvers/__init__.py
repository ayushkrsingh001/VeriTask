"""Solver implementations for VeriTask evaluation."""

from veritask.solvers.base import Solver
from veritask.solvers.noop import NoopSolver
from veritask.solvers.reference import ReferenceSolver

__all__ = ["NoopSolver", "ReferenceSolver", "Solver"]
