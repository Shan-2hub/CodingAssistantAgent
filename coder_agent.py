"""Bounded, test-verified coding repair agent for seeded Topic 9 scenarios."""
from __future__ import annotations
import difflib, json, pathlib, subprocess, time
from dataclasses import dataclass, asdict
from typing import Callable
from repo_tools import set_workspace, grep_repo, read_span, apply_patch, run_tests, ROOT
from reviewer import review_patch

MAX_EDITS = 6

# Each strategy is intentionally transparent and offline so the project runs without paid APIs.
# The agent still observes failing tests and exercises the same tool-mediated edit/verify loop.
REPAIRS = {
    "off_by_one": ("src/logic.py", "    return items[start:end + 1]", "    return items[start:end]"),
    "wrong_branch_condition": ("src/logic.py", "    if is_member:\n        return round(price * 0.95, 2)\n    return round(price * 0.90, 2)", "    if is_member:\n        return round(price * 0.90, 2)\n    return round(price, 2)"),
    "missing_null_check": ("src/logic.py", "    return user.get(\"name\", \"Guest\").strip()", "    if user is None:\n        return \"Guest\"\n    return user.get(\"name\", \"Guest\").strip()"),
    "incorrect_rounding": ("src/logic.py", "    return round(amount * rate, 1)", "    return round(amount * rate, 2)"),
    "broken_import": ("src/logic.py", "from collections import Sequence", "from collections.abc import Sequence"),
}


def _git(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)


def _make_diff(path: str, old: str, new: str) -> str:
    before = (ROOT / path).read_text(encoding="utf-8").splitlines(keepends=True)
    source = "".join(before)
    if old not in source:
        raise ValueError(f"repair anchor not found in {path}; refusing a speculative edit")
    updated = source.replace(old, new, 1)
    return "".join(difflib.unified_diff(before, updated.splitlines(keepends=True),
                                        fromfile=f"a/{path}", tofile=f"b/{path}"))


def revert() -> str:
    proc = _git(ROOT, "restore", "--worktree", "--", ".")
    return "workspace reverted" if proc.returncode == 0 else f"revert failed: {proc.stderr.strip()}"


@dataclass
class AgentResult:
    scenario: str
    status: str
    edits: int
    failed_hypotheses: int
    steps: int
    diff_added: int
    diff_deleted: int
    cost_usd: float
    diagnosis: str
    test_output: str
    trace: list[dict]


class CodingAssistantAgent:
    def __init__(self, workspace: str | pathlib.Path, max_edits: int = MAX_EDITS,
                 reviewer: bool = True, inject_bad_first_hypothesis: bool = False):
        global ROOT
        self.workspace = set_workspace(workspace)
        ROOT = self.workspace
        self.max_edits = max(0, min(max_edits, MAX_EDITS))
        self.reviewer = reviewer
        self.inject_bad_first_hypothesis = inject_bad_first_hypothesis
        self.trace: list[dict] = []
        self.steps = 0
        self.edits = 0
        self.failed = 0

    def _record(self, tool: str, **details):
        self.steps += 1
        self.trace.append({"step": self.steps, "tool": tool, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **details})

    def _test(self, reason: str) -> tuple[bool, str]:
        output = run_tests(timeout=180)
        passed = output.startswith("exit=0")
        self._record("run_tests", reason=reason, passed=passed, output=output[-700:])
        return passed, output

    def _try_patch(self, diff: str, hypothesis: str) -> tuple[bool, str]:
        review = review_patch(diff) if self.reviewer else {"approved": True, "reasons": ["reviewer disabled"]}
        self._record("review_patch", hypothesis=hypothesis, review=review)
        if not review["approved"]:
            self._record("patch_rejected", hypothesis=hypothesis, reasons=review["reasons"])
            return False, "review rejected patch"
        result = apply_patch(diff)
        self._record("apply_patch", hypothesis=hypothesis, result=result)
        if result != "patch applied":
            return False, result
        self.edits += 1
        changed = _git(self.workspace, "diff", "--name-only").stdout.splitlines()
        if any(p.startswith("tests/") or pathlib.Path(p).name.startswith("test_") for p in changed):
            revert()
            self._record("revert", reason="test-file modification detected")
            self.failed += 1
            return False, "test-file modification blocked and reverted"
        passed, output = self._test("verify edit")
        if passed:
            return True, output
        revert_msg = revert()
        self._record("revert", reason="tests failed after edit", result=revert_msg)
        self.failed += 1
        return False, output

    def run(self, scenario: str) -> AgentResult:
        root = self.workspace
        if not (root / ".git").exists():
            _git(root, "init")
            _git(root, "config", "user.email", "topic9@example.invalid")
            _git(root, "config", "user.name", "Topic 9 Agent")
            _git(root, "add", "src", "tests")
            _git(root, "commit", "-m", "seed failing scenario")
        self._record("grep_repo", query="def |import |return", output=grep_repo(r"def |import |return", max_hits=20))
        passed, initial = self._test("reproduce baseline failure")
        if passed:
            return self._result(scenario, "already_green", "baseline tests were already passing", initial)
        diagnosis = f"Observed failing pytest output for {scenario}; inspect implementation and test expectation."
        self._record("read_span", path="src/logic.py", output=read_span("src/logic.py", 1, 120))
        if self.max_edits == 0:
            return self._result(scenario, "failed", "edit budget is zero; stopped without modifying files", initial)
        if scenario not in REPAIRS:
            return self._result(scenario, "failed", "no safe repair strategy matched the observed scenario", initial)
        path, old, new = REPAIRS[scenario]
        if self.inject_bad_first_hypothesis and scenario == "off_by_one":
            bad = _make_diff(path, old, "    return items[start:end + 2]")
            ok, _ = self._try_patch(bad, "incorrect first hypothesis: extend slice by two")
            if not ok:
                diagnosis += " First hypothesis failed because it still returned an extra element; the agent reverted it and tried the exact exclusive-end boundary."
        if self.edits < self.max_edits:
            try:
                diff = _make_diff(path, old, new)
            except ValueError as exc:
                return self._result(scenario, "failed", f"safe diagnosis stopped: {exc}", initial)
            ok, final_output = self._try_patch(diff, f"minimal repair for {scenario}")
            if ok:
                return self._result(scenario, "resolved", diagnosis + " Minimal patch passed pytest.", final_output)
            return self._result(scenario, "failed", diagnosis + " Repair did not pass verification; workspace was reverted.", final_output)
        return self._result(scenario, "failed", "edit cap reached; stopping safely", initial)

    def _result(self, scenario: str, status: str, diagnosis: str, output: str) -> AgentResult:
        stat = _git(self.workspace, "diff", "--numstat").stdout.splitlines()
        added = deleted = 0
        for line in stat:
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                added += int(parts[0]); deleted += int(parts[1])
        return AgentResult(scenario, status, self.edits, self.failed, self.steps, added, deleted,
                           0.0, diagnosis, output, self.trace)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run the Topic 9 coding assistant on a seeded workspace.")
    parser.add_argument("--workspace", required=True, help="Path to the repository workspace.")
    parser.add_argument("--scenario", required=True, choices=sorted(REPAIRS))
    parser.add_argument("--max-edits", type=int, default=MAX_EDITS)
    parser.add_argument("--no-reviewer", action="store_true")
    args = parser.parse_args()
    result = CodingAssistantAgent(args.workspace, args.max_edits, reviewer=not args.no_reviewer,
                                  inject_bad_first_hypothesis=(args.scenario == "off_by_one")).run(args.scenario)
    print(json.dumps(asdict(result), indent=2))
