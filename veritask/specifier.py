"""Requirement and TASK.md specification renderer."""

from __future__ import annotations

import re
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from veritask.models import Difficulty, Requirement
from veritask.templates.registry import TemplateSpec

_CONTRACT_MARKER = "<!-- CONTRACT -->"
_REQ_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(REQ-\d+)\s*:\s*(.+?)\s*$")


def render_requirements_and_contract(
    template: TemplateSpec,
    params: dict[str, Any],
) -> tuple[list[Requirement], str]:
    """Render requirements.md.j2 and parse numbered REQ items and interface contract."""
    env = Environment(
        loader=FileSystemLoader(str(template.template_dir)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    ctx = dict(params)
    ctx["template"] = template
    rendered = env.get_template("requirements.md.j2").render(**ctx)

    if _CONTRACT_MARKER not in rendered:
        raise ValueError(
            f"Template '{template.id}' requirements.md.j2 is missing '{_CONTRACT_MARKER}' delimiter."
        )

    req_part, contract_part = rendered.split(_CONTRACT_MARKER, maxsplit=1)
    requirements: list[Requirement] = []
    for line in req_part.splitlines():
        match = _REQ_LINE_RE.match(line)
        if match:
            requirements.append(Requirement(id=match.group(1), text=match.group(2)))

    if not requirements:
        raise ValueError(f"Template '{template.id}' produced no REQ-n lines.")

    return requirements, contract_part.strip()


def build_task_markdown(
    task_id: str,
    template: TemplateSpec,
    requirements: list[Requirement],
    interface_contract: str,
    difficulty: Difficulty,
    difficulty_score: float,
) -> str:
    """Build the solver-facing TASK.md markdown document."""
    req_lines = "\n".join(f"- **{req.id}**: {req.text}" for req in requirements)
    files_list = sorted(set(template.files_to_modify + template.new_files))
    files_md = "\n".join(f"- `{path}`" for path in files_list) if files_list else "- (See repository)"

    return (
        f"# {template.title}\n\n"
        f"- **Task ID:** `{task_id}`\n"
        f"- **Template:** `{template.id}`\n"
        f"- **Type:** `{template.task_type.value}`\n"
        f"- **Category:** `{template.category}`\n"
        f"- **Difficulty:** `{difficulty.value}` (score: {difficulty_score:.2f})\n\n"
        f"## Requirements\n\n"
        f"{req_lines}\n\n"
        f"## Interface Contract\n\n"
        f"{interface_contract}\n\n"
        f"## Files to Inspect / Modify\n\n"
        f"{files_md}\n\n"
        f"## Example Tests\n\n"
        f"Sample tests are provided in `public_tests/` to illustrate expected behavior.\n"
        f"Your solution must pass the complete hidden test suite as well as all existing repository tests.\n"
    )
