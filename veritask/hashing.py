"""Deterministic hashing and canonical JSON utilities."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def canonical_json(obj: Any) -> str:
    """Serialize an object to canonical JSON with sorted keys and no whitespace."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_bytes(data: bytes) -> str:
    """Compute hex SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    """Compute hex SHA-256 digest of UTF-8 text with normalized LF line endings."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return sha256_bytes(normalized.encode("utf-8"))


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 digest of a file's bytes (normalizing CRLF for text determinism)."""
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
        return sha256_text(text)
    except UnicodeDecodeError:
        return sha256_bytes(data)


def sha256_dir(
    dir_path: Path,
    extensions: tuple[str, ...] | None = (".py",),
    ignore_dirs: tuple[str, ...] = ("__pycache__", ".pytest_cache", ".git"),
) -> str:
    """Compute a deterministic SHA-256 over sorted (relative_posix_path, normalized_bytes) in a directory."""
    hasher = hashlib.sha256()
    if not dir_path.exists():
        return hasher.hexdigest()

    candidates: list[tuple[str, Path]] = []
    for item in dir_path.rglob("*"):
        if not item.is_file():
            continue
        rel = item.relative_to(dir_path)
        if any(part in ignore_dirs or part.endswith(".egg-info") for part in rel.parts):
            continue
        if extensions is not None and item.suffix not in extensions:
            continue
        candidates.append((rel.as_posix(), item))

    candidates.sort(key=lambda pair: pair[0])
    for rel_posix, file_path in candidates:
        hasher.update(rel_posix.encode("utf-8"))
        hasher.update(b"\x00")
        raw = file_path.read_bytes().replace(b"\r\n", b"\n")
        hasher.update(raw)
        hasher.update(b"\x00")
    return hasher.hexdigest()


def compute_task_id(template_id: str, params: dict[str, Any], base_hash: str) -> str:
    """Compute deterministic 12-char hex task_id = sha256(template_id + canonical(params) + base_hash)[:12]."""
    payload = f"{template_id}{canonical_json(params)}{base_hash}"
    return sha256_bytes(payload.encode("utf-8"))[:12]
