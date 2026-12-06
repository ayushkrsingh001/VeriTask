"""Seeded round-robin task proposer with parameter deduplication."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from veritask.hashing import canonical_json
from veritask.models import CodebaseProfile
from veritask.templates.registry import TemplateSpec, filter_applicable_templates


def _normalize_params(template_id: str, params: dict[str, Any]) -> dict[str, Any]:
    """Normalize conditional parameters so inactive branches don't create false uniqueness."""
    normalized = dict(params)
    if template_id == "discount_codes":
        if normalized.get("kind") == "percent":
            normalized["value_fixed"] = None
        elif normalized.get("kind") == "fixed":
            normalized["value_percent"] = None
            normalized["rounding"] = None
    return normalized


def _sample_params(template: TemplateSpec, rng: random.Random) -> dict[str, Any]:
    sampled: dict[str, Any] = {}
    for param_name in sorted(template.params.keys()):
        spec = template.params[param_name]
        choices = list(spec.get("choices", []))
        if not choices:
            raise ValueError(f"Template '{template.id}' param '{param_name}' has no choices")
        sampled[param_name] = rng.choice(choices)
    return _normalize_params(template.id, sampled)


def propose_tasks(
    profile: CodebaseProfile,
    count: int,
    seed: int,
    templates_root: Path | None = None,
    max_retries: int = 50,
) -> list[tuple[TemplateSpec, dict[str, Any]]]:
    """Propose `count` unique (template, params) tasks using a deterministic seeded RNG."""
    applicable = filter_applicable_templates(profile, templates_root=templates_root)
    if not applicable:
        raise ValueError("No applicable templates found for the target codebase.")

    rng = random.Random(seed)
    seen: set[tuple[str, str]] = set()
    proposals: list[tuple[TemplateSpec, dict[str, Any]]] = []

    for idx in range(count):
        template = applicable[idx % len(applicable)]
        chosen_params: dict[str, Any] | None = None
        for _ in range(max_retries):
            candidate = _sample_params(template, rng)
            key = (template.id, canonical_json(candidate))
            if key not in seen:
                seen.add(key)
                chosen_params = candidate
                break

        if chosen_params is None:
            # Fallback to deterministic first unused combination if random sampling exhausted
            raise RuntimeError(
                f"Could not sample unique params for template '{template.id}' after {max_retries} retries"
            )
        proposals.append((template, chosen_params))

    return proposals
