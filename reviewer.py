"""Lightweight pre-test reviewer. This is a deterministic safety gate, not an LLM."""
from __future__ import annotations
import pathlib, re

DANGEROUS = re.compile(r"\b(subprocess|os\.system|eval\s*\(|exec\s*\(|socket|urllib|requests\.)")


def review_patch(diff: str) -> dict:
    files, additions, deletions = [], 0, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line[4:].split("\t", 1)[0]
            if name.startswith("b/"):
                name = name[2:]
            if name != "/dev/null":
                files.append(name)
        elif line.startswith("+ ") or (line.startswith("+") and not line.startswith("+++")):
            additions += 1
        elif line.startswith("-") and not line.startswith("---"):
            deletions += 1
    reasons = []
    if not files:
        reasons.append("no target file identified")
    if any("test" in pathlib.Path(x).name.lower() or "/tests/" in x.replace("\\", "/") for x in files):
        reasons.append("test files must not be modified")
    if any(pathlib.PurePosixPath(x).is_absolute() or ".." in pathlib.PurePosixPath(x).parts for x in files):
        reasons.append("path traversal detected")
    if additions + deletions > 30:
        reasons.append("diff is too large (>30 changed lines)")
    if DANGEROUS.search(diff):
        reasons.append("diff contains a high-risk execution or network primitive")
    return {"approved": not reasons, "files": files, "additions": additions,
            "deletions": deletions, "reasons": reasons}
