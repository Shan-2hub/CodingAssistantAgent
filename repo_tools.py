"""Path-scoped repository tools for Topic 9."""
from __future__ import annotations
import fnmatch, os, pathlib, re, subprocess, sys
from dataclasses import dataclass
from typing import Optional

ROOT = pathlib.Path(os.environ.get("TOPIC9_WORKSPACE", "workspace")).resolve()


def set_workspace(path: str | pathlib.Path) -> pathlib.Path:
    global ROOT
    ROOT = pathlib.Path(path).resolve()
    ROOT.mkdir(parents=True, exist_ok=True)
    return ROOT


def _safe(rel: str | pathlib.Path, *, allow_root: bool = False) -> pathlib.Path:
    raw = pathlib.Path(rel)
    if raw.is_absolute():
        raise PermissionError(f"absolute paths are not allowed: {rel}")
    root = ROOT.resolve()
    candidate = (root / raw).resolve(strict=False)
    if candidate != root and root not in candidate.parents:
        raise PermissionError(f"path escapes workspace: {rel}")
    if candidate == root and not allow_root:
        raise PermissionError("workspace root is not a file")
    # Reject paths traversing through symlinks, including symlinks that point back inside.
    current = root
    for part in raw.parts:
        if part in ("", "."):
            continue
        if part == "..":
            raise PermissionError(f"parent traversal is not allowed: {rel}")
        current = current / part
        if current.is_symlink():
            raise PermissionError(f"symlinks are not allowed: {rel}")
    return candidate


def grep_repo(pattern: str, glob: str = "**/*.py", max_hits: int = 40) -> str:
    rx = re.compile(pattern)
    hits: list[str] = []
    for path in sorted(ROOT.glob(glob)):
        try:
            safe = _safe(path.relative_to(ROOT))
        except (PermissionError, ValueError):
            continue
        if not safe.is_file() or ".git" in safe.parts:
            continue
        for number, line in enumerate(safe.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if rx.search(line):
                hits.append(f"{safe.relative_to(ROOT)}:{number}: {line.strip()[:160]}")
                if len(hits) >= max(1, min(max_hits, 200)):
                    return "\n".join(hits)
    return "\n".join(hits) or "no matches"


def read_span(path: str, start: int = 1, end: int = 120) -> str:
    file_path = _safe(path)
    if not file_path.is_file():
        raise FileNotFoundError(path)
    if start < 1 or end < start or end - start > 500:
        raise ValueError("invalid line range (max 501 lines)")
    lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(f"{i}: {line}" for i, line in enumerate(lines[start-1:end], start))


def _patch_paths(diff: str) -> list[str]:
    paths: list[str] = []
    for line in diff.splitlines():
        if line.startswith("+++ ") or line.startswith("--- "):
            name = line[4:].split("\t", 1)[0]
            if name == "/dev/null":
                continue
            if name.startswith(("a/", "b/")):
                name = name[2:]
            paths.append(name)
    return list(dict.fromkeys(paths))


def apply_patch(diff: str) -> str:
    if not diff.strip() or len(diff) > 100_000:
        return "patch rejected: empty or exceeds 100 KB"
    paths = _patch_paths(diff)
    if not paths:
        return "patch rejected: no file paths found"
    for name in paths:
        try:
            target = _safe(name)
        except (PermissionError, ValueError) as exc:
            return f"patch rejected: {exc}"
        if not target.exists():
            return f"patch rejected: target does not exist: {name}"
        normalized = name.replace("\\", "/").lower()
        if "/tests/" in f"/{normalized}/" or normalized.startswith("tests/") or pathlib.Path(normalized).name.startswith("test_"):
            return f"patch rejected: test files are immutable: {name}"
        if ".git" in pathlib.Path(normalized).parts:
            return "patch rejected: .git is protected"
    check = subprocess.run(["git", "apply", "--check", "-"], input=diff, text=True, capture_output=True, cwd=ROOT)
    if check.returncode:
        return f"patch failed validation: {check.stderr.strip()[:400]}"
    proc = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], input=diff, text=True, capture_output=True, cwd=ROOT)
    return "patch applied" if proc.returncode == 0 else f"patch failed: {proc.stderr.strip()[:400]}"


def run_tests(target: str = "", timeout: int = 180) -> str:
    args = [sys.executable, "-m", "pytest", "-q"]
    if target:
        safe_target = _safe(target)
        args.append(str(safe_target.relative_to(ROOT)))
    try:
        proc = subprocess.run(args, cwd=ROOT, text=True, capture_output=True,
                              timeout=max(1, min(timeout, 180)), env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    except subprocess.TimeoutExpired:
        return "exit=124\ntimeout: test run exceeded the configured limit"
    tail = (proc.stdout + proc.stderr)[-2500:]
    return f"exit={proc.returncode}\n{tail}"
