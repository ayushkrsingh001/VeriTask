"""Pydantic v2 data contracts for VeriTask."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class TaskType(str, Enum):
    """Supported benchmark task categories."""

    FEATURE = "feature"
    BUGFIX = "bugfix"
    REFACTOR = "refactor"


class Difficulty(str, Enum):
    """Task difficulty tiers."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class Requirement(BaseModel):
    """Single numbered requirement in a task specification."""

    id: str
    text: str


class TaskSpec(BaseModel):
    """Full specification of a generated coding task."""

    task_id: str
    template_id: str
    task_type: TaskType
    title: str
    category: str
    params: dict[str, Any]
    requirements: list[Requirement]
    interface_contract: str
    files_to_modify: list[str]
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    difficulty: Difficulty
    difficulty_score: float
    seed: int
    generator: str = "template"


class GateResult(BaseModel):
    """Outcome of a single validation gate (G1..G8)."""

    gate: str
    name: str
    passed: bool
    details: str = ""
    duration_s: float = 0.0


class ValidationReport(BaseModel):
    """Aggregated validation results for a single task."""

    task_id: str
    gates: list[GateResult]
    passed: bool
    flake_runs: int
    flake_rate: float
    mutation_score: float | None
    reference_patch_sha: str


class SolverResult(BaseModel):
    """Evaluation result of running a solver on a single task."""

    task_id: str
    solver: str
    resolved: bool
    f2p_passed: int
    f2p_total: int
    p2p_passed: int
    p2p_total: int
    score: float
    notes: str = ""


class FunctionInfo(BaseModel):
    """Metadata for a public function or method discovered by the analyzer."""

    name: str
    signature: str
    lineno: int


class ClassInfo(BaseModel):
    """Metadata for a class discovered by the analyzer."""

    name: str
    methods: list[FunctionInfo] = Field(default_factory=list)
    lineno: int


class ModuleInfo(BaseModel):
    """Metadata for a Python module in the target repository."""

    path: str
    module_name: str
    loc: int
    classes: list[ClassInfo] = Field(default_factory=list)
    functions: list[FunctionInfo] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)


class CodebaseProfile(BaseModel):
    """Structured AST + pytest profile of a target repository."""

    target_path: str
    base_hash: str
    modules: list[ModuleInfo] = Field(default_factory=list)
    total_loc: int = 0
    num_tests: int = 0
    test_node_ids: list[str] = Field(default_factory=list)
    import_graph: dict[str, list[str]] = Field(default_factory=dict)
    extension_points: dict[str, list[str]] = Field(default_factory=dict)
    all_classes: list[str] = Field(default_factory=list)
    all_functions: list[str] = Field(default_factory=list)


class PytestOutcome(BaseModel):
    """Outcome of executing pytest inside the sandbox."""

    returncode: int
    outcomes: dict[str, str] = Field(default_factory=dict)  # nodeid -> passed|failed|error
    stdout_tail: str = ""
    timed_out: bool = False
    duration_s: float = 0.0
