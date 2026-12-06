"""Pure-Python unified diff generation and application utilities."""

from __future__ import annotations

import difflib
import re
from pathlib import Path

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class PatchError(RuntimeError):
    """Raised when a unified diff cannot be parsed or cleanly applied."""


def compute_unified_diff(base_dir: Path, modified_dir: Path) -> str:
    """Compute a deterministic unified diff from base_dir to modified_dir."""
    base_files = _collect_relative_files(base_dir)
    mod_files = _collect_relative_files(modified_dir)
    all_paths = sorted(set(base_files) | set(mod_files))

    chunks: list[str] = []
    for rel_posix in all_paths:
        base_text = base_files.get(rel_posix)
        mod_text = mod_files.get(rel_posix)
        if base_text == mod_text:
            continue

        base_lines = base_text.splitlines(keepends=True) if base_text is not None else []
        mod_lines = mod_text.splitlines(keepends=True) if mod_text is not None else []
        fromfile = f"a/{rel_posix}" if base_text is not None else "/dev/null"
        tofile = f"b/{rel_posix}" if mod_text is not None else "/dev/null"

        diff_lines = list(
            difflib.unified_diff(
                base_lines,
                mod_lines,
                fromfile=fromfile,
                tofile=tofile,
                lineterm="",
            )
        )
        if not diff_lines:
            continue
        # Ensure each diff line ends cleanly with \n when joined
        normalized_lines: list[str] = []
        for idx, line in enumerate(diff_lines):
            if idx < 2:
                normalized_lines.append(line.rstrip("\r\n") + "\n")
            else:
                if line.endswith("\n"):
                    normalized_lines.append(line.replace("\r\n", "\n"))
                else:
                    normalized_lines.append(line + "\n")
        chunks.append(f"diff --git a/{rel_posix} b/{rel_posix}\n" + "".join(normalized_lines))

    return "".join(chunks)


def apply_unified_diff(repo_dir: Path, patch_text: str) -> None:
    """Apply a unified diff to repo_dir in pure Python without requiring git."""
    if not patch_text.strip():
        return

    lines = patch_text.replace("\r\n", "\n").splitlines(keepends=True)
    idx = 0
    n = len(lines)
    applied_any = False

    while idx < n:
        line = lines[idx]
        if line.startswith("diff --git "):
            idx += 1
            continue
        if line.startswith("--- "):
            old_header = line[4:].strip()
            idx += 1
            if idx >= n or not lines[idx].startswith("+++ "):
                raise PatchError(f"Malformed patch: expected '+++' after '--- {old_header}'")
            new_header = lines[idx][4:].strip()
            idx += 1

            old_rel = _strip_prefix(old_header)
            new_rel = _strip_prefix(new_header)
            target_rel = new_rel if new_rel != "/dev/null" else old_rel
            target_path = repo_dir / target_rel

            hunks: list[tuple[int, int, int, int, list[str]]] = []
            while idx < n and lines[idx].startswith("@@ "):
                m = _HUNK_RE.match(lines[idx])
                if not m:
                    raise PatchError(f"Malformed hunk header: {lines[idx]!r}")
                old_start = int(m.group(1))
                old_len = int(m.group(2)) if m.group(2) is not None else 1
                new_start = int(m.group(3))
                new_len = int(m.group(4)) if m.group(4) is not None else 1
                idx += 1
                hunk_lines: list[str] = []
                while idx < n and not lines[idx].startswith(("@@ ", "diff --git ", "--- ")):
                    if lines[idx].startswith("\\ No newline at end of file"):
                        idx += 1
                        continue
                    hunk_lines.append(lines[idx])
                    idx += 1
                hunks.append((old_start, old_len, new_start, new_len, hunk_lines))

            if new_rel == "/dev/null":
                if target_path.exists():
                    target_path.unlink()
                applied_any = True
                continue

            if old_rel == "/dev/null":
                orig_lines: list[str] = []
            else:
                if not target_path.exists():
                    raise PatchError(f"Target file does not exist for patching: {target_rel}")
                orig_lines = target_path.read_text(encoding="utf-8").replace("\r\n", "\n").splitlines(keepends=True)

            patched_lines = _apply_hunks(orig_lines, hunks, target_rel)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            with target_path.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(patched_lines))
            applied_any = True
        else:
            idx += 1

    if not applied_any:
        raise PatchError("Patch contained no valid file diffs.")


def extract_added_lines_by_file(patch_text: str) -> dict[str, set[int]]:
    """Return 1-based line numbers of added/modified lines per relative file path in a unified diff."""
    result: dict[str, set[int]] = {}
    lines = patch_text.replace("\r\n", "\n").splitlines()
    current_file: str | None = None
    new_lineno = 0

    for line in lines:
        if line.startswith("+++ "):
            rel = _strip_prefix(line[4:].strip())
            current_file = None if rel == "/dev/null" else rel
            if current_file is not None:
                result.setdefault(current_file, set())
        elif line.startswith("@@ "):
            m = _HUNK_RE.match(line)
            if m:
                new_lineno = int(m.group(3))
        elif current_file is not None:
            if line.startswith("+") and not line.startswith("+++"):
                result[current_file].add(new_lineno)
                new_lineno += 1
            elif line.startswith(" "):
                new_lineno += 1
    return result


def extract_added_source_lines(patch_text: str) -> list[str]:
    """Return all added source code lines (excluding diff headers) from a patch."""
    added: list[str] = []
    for line in patch_text.replace("\r\n", "\n").splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:])
    return added


def _strip_prefix(header_path: str) -> str:
    if header_path == "/dev/null":
        return header_path
    if header_path.startswith(("a/", "b/")):
        return header_path[2:]
    return header_path


def _apply_hunks(
    orig_lines: list[str],
    hunks: list[tuple[int, int, int, int, list[str]]],
    target_rel: str,
) -> list[str]:
    out: list[str] = []
    cursor = 0  # 0-based index into orig_lines

    for old_start, _old_len, _new_start, _new_len, hunk_lines in hunks:
        start_idx = max(0, old_start - 1)
        if start_idx < cursor:
            raise PatchError(f"Overlapping hunks in {target_rel}")
        out.extend(orig_lines[cursor:start_idx])
        pos = start_idx

        for hline in hunk_lines:
            tag = hline[:1]
            content = hline[1:]
            if tag == " ":
                if pos >= len(orig_lines) or orig_lines[pos].rstrip("\n") != content.rstrip("\n"):
                    raise PatchError(f"Context mismatch in {target_rel} at line {pos + 1}")
                out.append(orig_lines[pos])
                pos += 1
            elif tag == "-":
                if pos >= len(orig_lines) or orig_lines[pos].rstrip("\n") != content.rstrip("\n"):
                    raise PatchError(f"Deletion mismatch in {target_rel} at line {pos + 1}")
                pos += 1
            elif tag == "+":
                out.append(content)
            else:
                raise PatchError(f"Unexpected hunk line prefix {tag!r} in {target_rel}")

        cursor = pos

    out.extend(orig_lines[cursor:])
    return out


def _collect_relative_files(root: Path) -> dict[str, str]:
    ignore = {"__pycache__", ".pytest_cache", ".git"}
    files: dict[str, str] = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in ignore or part.endswith(".egg-info") for part in rel.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        except UnicodeDecodeError:
            continue
        files[rel.as_posix()] = text
    return files
