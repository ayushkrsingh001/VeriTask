"""Template discovery, loading, and codebase applicability matching."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from veritask.models import CodebaseProfile, TaskType

TEMPLATES_ROOT = Path(__file__).resolve().parent


class TemplateSpec(BaseModel):
    """Metadata and parameter domains loaded from a template.yaml file."""

    id: str
    title: str
    task_type: TaskType
    category: str
    requires: dict[str, list[str]] = Field(default_factory=dict)
    files_to_modify: list[str] = Field(default_factory=list)
    new_files: list[str] = Field(default_factory=list)
    params: dict[str, dict[str, Any]] = Field(default_factory=dict)
    expected_f2p_min: int = 1
    template_dir: Path


def load_templates(templates_root: Path | None = None) -> list[TemplateSpec]:
    """Discover and load all valid templates sorted by template id."""
    root = templates_root or TEMPLATES_ROOT
    templates: list[TemplateSpec] = []
    for yaml_path in sorted(root.glob("*/template.yaml")):
        raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        raw["template_dir"] = yaml_path.parent
        templates.append(TemplateSpec(**raw))
    templates.sort(key=lambda t: t.id)
    return templates


def is_applicable(template: TemplateSpec, profile: CodebaseProfile) -> bool:
    """Return True if the analyzed codebase satisfies all template requirements."""
    req_classes = set(template.requires.get("classes", []))
    req_funcs = set(template.requires.get("functions", []))
    if not req_classes.issubset(set(profile.all_classes)):
        return False
    if not req_funcs.issubset(set(profile.all_functions)):
        return False
    return True


def filter_applicable_templates(
    profile: CodebaseProfile,
    templates_root: Path | None = None,
) -> list[TemplateSpec]:
    """Return all templates applicable to the given CodebaseProfile, sorted by id."""
    return [t for t in load_templates(templates_root) if is_applicable(t, profile)]
