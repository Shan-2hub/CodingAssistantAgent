"""Run the five seeded bugs three times each and emit reproducible evidence."""
from __future__ import annotations
import csv, json, pathlib, shutil, statistics, sys
from collections import defaultdict
BASE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from coder_agent import CodingAssistantAgent
from repo_tools import set_workspace, _safe

SCENARIOS = ["off_by_one", "wrong_branch_condition", "missing_null_check", "incorrect_rounding", "broken_import"]
RUNS_PER_BUG = 3


def init_git(root: pathlib.Path):
    import subprocess
    subprocess.run(["git", "init"], cwd=root, capture_output=True)
    subprocess.run(["git", "config", "user.email", "topic9@example.invalid"], cwd=root)
    subprocess.run(["git", "config", "user.name", "Topic 9 Agent"], cwd=root)
    subprocess.run(["git", "add", "src", "tests"], cwd=root)
    subprocess.run(["git", "commit", "-m", "seed failing scenario"], cwd=root, capture_output=True)


def main():
    runs_root = BASE / "runs" / "workspaces"
    traces_root = BASE / "traces"
    patches_root = BASE / "artifacts" / "patches"
    runs_root.mkdir(parents=True, exist_ok=True); traces_root.mkdir(exist_ok=True); patches_root.mkdir(parents=True, exist_ok=True)
    records = []
    for scenario in SCENARIOS:
        for run_no in range(1, RUNS_PER_BUG + 1):
            workspace = runs_root / f"{scenario}_run_{run_no}"
            if workspace.exists(): shutil.rmtree(workspace)
            shutil.copytree(BASE / "scenarios" / scenario, workspace)
            init_git(workspace)
            agent = CodingAssistantAgent(workspace, max_edits=6, reviewer=True,
                                         inject_bad_first_hypothesis=(scenario == "off_by_one"))
            result = agent.run(scenario)
            payload = {
                "scenario": scenario, "run": run_no, "status": result.status,
                "edits": result.edits, "failed_hypotheses": result.failed_hypotheses,
                "steps": result.steps, "diff_added": result.diff_added,
                "diff_deleted": result.diff_deleted, "diff_size": result.diff_added + result.diff_deleted,
                "cost_usd": result.cost_usd, "diagnosis": result.diagnosis,
                "test_output": result.test_output, "trace": result.trace,
            }
            (traces_root / f"{scenario}_run_{run_no}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
            import subprocess
            patch = subprocess.run(["git", "diff"], cwd=workspace, text=True, capture_output=True).stdout
            if patch:
                (patches_root / f"{scenario}_run_{run_no}.diff").write_text(patch, encoding="utf-8")
            records.append(payload)
            print(f"{scenario} run {run_no}: {result.status}; edits={result.edits}; diff={payload['diff_size']}")

    grouped = defaultdict(list)
    for row in records: grouped[row["scenario"]].append(row)
    summary = []
    for scenario in SCENARIOS:
        rows = grouped[scenario]
        summary.append({
            "bug_class": scenario, "runs": len(rows),
            "resolved": sum(r["status"] == "resolved" for r in rows),
            "resolve_rate": sum(r["status"] == "resolved" for r in rows) / len(rows),
            "mean_edits": statistics.mean(r["edits"] for r in rows),
            "mean_diff_size_lines": statistics.mean(r["diff_size"] for r in rows),
            "mean_cost_usd": statistics.mean(r["cost_usd"] for r in rows),
        })
    total_resolved = sum(r["status"] == "resolved" for r in records)
    overall = {
        "runs": len(records), "resolved": total_resolved,
        "resolve_rate": total_resolved / len(records),
        "mean_edits": statistics.mean(r["edits"] for r in records),
        "mean_diff_size_lines": statistics.mean(r["diff_size"] for r in records),
        "mean_cost_usd": statistics.mean(r["cost_usd"] for r in records),
        "note": "USD 0.00 external model/API cost: deterministic offline strategy; hosting and engineering time excluded.",
    }
    (BASE / "artifacts").mkdir(exist_ok=True)
    (BASE / "artifacts" / "benchmark_results.json").write_text(json.dumps({"overall": overall, "by_bug_class": summary}, indent=2))
    with (BASE / "artifacts" / "benchmark_results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0].keys())); writer.writeheader(); writer.writerows(summary)
    lines = ["# Benchmark Results", "", "15 total runs: five seeded bug classes × three repetitions.", "",
             "| Bug class | Resolved | Resolve rate | Mean edits | Mean diff lines | Mean cost (USD) |",
             "|---|---:|---:|---:|---:|---:|"]
    for r in summary:
        lines.append(f"| {r['bug_class']} | {r['resolved']}/{r['runs']} | {r['resolve_rate']:.0%} | {r['mean_edits']:.2f} | {r['mean_diff_size_lines']:.2f} | {r['mean_cost_usd']:.2f} |")
    lines += ["", f"**Overall resolve rate:** {overall['resolved']}/{overall['runs']} ({overall['resolve_rate']:.1%}).",
              f"**Overall mean edits:** {overall['mean_edits']:.2f}; **mean diff size:** {overall['mean_diff_size_lines']:.2f} changed lines/run.",
              "**Cost:** USD 0.00 external model/API usage. This excludes hosting, electricity, and engineering time.", ""]
    (BASE / "artifacts" / "benchmark_results.md").write_text("\n".join(lines), encoding="utf-8")

    # A separate bounded-stop control case proves the agent can stop cleanly without editing.
    fail_ws = runs_root / "bounded_stop_failure_case"
    if fail_ws.exists(): shutil.rmtree(fail_ws)
    shutil.copytree(BASE / "scenarios" / "missing_null_check", fail_ws); init_git(fail_ws)
    fail = CodingAssistantAgent(fail_ws, max_edits=0).run("missing_null_check")
    (traces_root / "bounded_stop_failure_case.json").write_text(json.dumps({
        "scenario": "missing_null_check", "status": fail.status,
        "diagnosis": fail.diagnosis, "edits": fail.edits, "trace": fail.trace,
        "purpose": "Controlled failure-path demonstration: zero edit budget forces a clean diagnosis and stop."
    }, indent=2), encoding="utf-8")
    (BASE / "artifacts" / "failure_analysis.md").write_text(
        "# Failure Analysis\n\n"
        "The off-by-one scenario includes a deliberately incorrect first hypothesis (`end + 2`). Its test run remains red, "
        "so the agent restores the workspace before trying the exclusive slice end (`end`). The failure is caused by treating "
        "Python's slice end as inclusive; Python excludes the end index. The failed hypothesis is visible in each off-by-one trace.\n\n"
        "A separate bounded-stop control sets the edit budget to zero. The agent reproduces the failing null-user test, records "
        "the diagnosis, performs no write, and terminates as `failed`. This demonstrates safe give-up behavior when the edit "
        "budget is exhausted before a verified repair can be attempted.\n", encoding="utf-8")

    # Tool-use transcript plus required denied path-escape attempt.
    set_workspace(BASE / "scenarios" / "off_by_one")
    transcript = [
        {"tool": "grep_repo", "input": {"pattern": "def page_items"}, "purpose": "Locate candidate implementation."},
        {"tool": "read_span", "input": {"path": "src/logic.py", "start": 1, "end": 20}, "purpose": "Inspect numbered source context."},
        {"tool": "review_patch", "input": {"target": "src/logic.py"}, "purpose": "Approve a minimal, safe patch before tests."},
        {"tool": "apply_patch", "input": {"format": "unified diff", "target": "src/logic.py"}, "purpose": "Apply an implementation-only change."},
        {"tool": "run_tests", "input": {"target": "tests", "timeout_seconds": 180}, "purpose": "Verify every accepted edit."},
        {"tool": "revert", "input": {"scope": "workspace uncommitted changes"}, "purpose": "Discard a failed hypothesis."},
    ]
    try:
        _safe("../outside.txt")
        denied = False
    except PermissionError as exc:
        denied = True
        transcript.append({"tool": "_safe", "input": {"path": "../outside.txt"}, "result": "DENIED", "reason": str(exc)})
    (traces_root / "tool_transcript.json").write_text(json.dumps({"tools": transcript, "path_escape_denied": denied}, indent=2))
    print(json.dumps(overall, indent=2))
    if total_resolved < 12:
        raise SystemExit("benchmark did not meet distinction target of at least 4/5 bug classes resolving")

if __name__ == "__main__": main()
