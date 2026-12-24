# Topic 9 — Coding Assistant Agent

A repository-aware coding assistant that diagnoses failing Python tests, searches and reads source files, proposes small unified-diff patches, verifies every edit with pytest, and restores failed hypotheses. It includes path-scoped tools, a reviewer gate, a Docker sandbox, five seeded bug classes, a 15-run benchmark, structured traces, and assessment evidence.

## Features

- **Repo tools:** `grep_repo`, `read_span`, `apply_patch` (unified diff), and `run_tests`.
- **Path containment:** absolute paths, `..` traversal, and symlink escapes are rejected. Patch destinations are checked before `git apply`; test files are immutable to the patch tool.
- **Edit–verify loop:** the agent reproduces failures, inspects source, proposes a minimal patch, runs tests, accepts only a green result, and restores the pre-edit bytes after a failed attempt. Six-edit cap per bug.
- **Reviewer agent (bonus):** rejects test-file changes, unsafe paths, empty diffs, and diffs larger than 20 changed lines before they reach the patch tool.
- **Sandbox:** Docker mode disables network access, drops Linux capabilities, enables `no-new-privileges`, and applies CPU, memory, PID, timeout, and workspace-mount limits.
- **Benchmark:** five bug classes × three runs = 15 trials; reports resolve rate, mean edits, mean diff size, runtime, and external API cost.
- **Evidence:** tool transcript, denied path-escape attempt, agent JSON traces, benchmark results, and a recorded failure diagnosis.

## Requirements

- Python 3.11 recommended.
- Git.
- Docker Engine for the full isolation boundary.
- Dependencies: `pytest==8.3.5` (pinned in `requirements.txt`).

## Setup

### Windows PowerShell

```powershell
cd Topic9_Coding_Assistant_Agent
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

### Linux / macOS

```bash
cd Topic9_Coding_Assistant_Agent
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

## Run each task

1. **Repo tools and security transcript**
   ```bash
   python record_tool_transcript.py
   ```
   Writes `evidence/tool_transcript.json`, showing one invocation of each required tool and a denied `../../outside.txt` attempt.

2. **Agent loop on the included sample repository**
   ```bash
   python run_demo.py
   ```
   Writes `traces/demo_trace.json`. The trace includes the failed first hypothesis, its revert, and the accepted verified patch.

3. **Docker sandbox**
   ```bash
   ./sandbox.sh ./workspace
   ```
   On Windows, run the same `docker run` command from `sandbox.sh` in Git Bash/WSL, or use Docker Desktop with the repository path mounted. For agent test runs, set `CODING_AGENT_SANDBOX=docker` to require Docker and fail closed when it is missing.

4. **Seeded benchmark**
   ```bash
   python benchmark.py
   ```
   Runs three trials for each of the five scenarios. Outputs are saved to `evidence/benchmark_results.json`, `evidence/benchmark_report.md`, and one structured JSON trace per run under `traces/`.

5. **Run the complete validation sequence**
   ```bash
   bash run_all.sh
   ```

## Agent design

```mermaid
flowchart TD
    A[User goal] --> B[Reproduce with pytest]
    B --> C{Tests green?}
    C -- Yes --> H[Finish verified]
    C -- No --> D[Search and read repository]
    D --> E[Planner proposes minimal patch]
    E --> F[Reviewer gate]
    F --> G[Apply patch]
    G --> I[Run tests again]
    I --> J{Exit code 0?}
    J -- Yes --> H
    J -- No --> K[Restore pre-edit snapshot]
    K --> L{Edit cap reached?}
    L -- No --> D
    L -- Yes --> M[Stop with diagnosis]
```

The included `HeuristicPlanner` is deterministic and model-free: it is an autonomous repair policy for common patterns, not a general-purpose substitute for a frontier LLM. The planner is replaceable through the `propose(test_output)` interface. It intentionally stops when it cannot identify a unique safe repository fix. No API key, cloud account, or paid inference service is required.

## Benchmark protocol and metrics

The fixture generator creates a clean Git repository for each trial. The injected defect is committed before the agent starts. The agent is run against the failing test suite; the score is green only when `pytest` exits with code zero. Mean diff size is the number of added plus deleted lines relative to the seeded commit. External API cost is zero because the planner makes no external model calls; it excludes compute/hosting, human review, and engineering time. One broken-import trial intentionally references an absent third-party SDK and has no matching implementation in the repository. The safe outcome is to stop and diagnose instead of inventing a dependency or editing tests.

## Sandbox restrictions and threats prevented

| Restriction | Threat reduced |
|---|---|
| `--network none` | Network exfiltration, remote command-and-control, downloading untrusted payloads |
| Only `workspace` mounted writable | Writes to unrelated host files and repositories |
| No host root/home mount | Broad host filesystem access |
| `--cap-drop ALL` and `no-new-privileges` | Privilege escalation and gaining additional Linux capabilities |
| `--cpus 1`, `--memory 1g` | Runaway CPU and memory exhaustion |
| `--pids-limit 128` | Fork-bomb process explosion |
| `timeout 180` | Runaway test or generated process |

The container has a writable workspace mount because patches must be applied there. Treat the workspace as disposable and do not mount secrets into the container. Docker is the required strong-sandbox mode. If Docker is not available and `CODING_AGENT_SANDBOX` is left as `auto`, `run_tests` falls back to a bounded local subprocess for development convenience; this fallback does **not** claim network isolation. Set `CODING_AGENT_SANDBOX=docker` in assessment runs to fail closed.

## Expected evidence files

- `evidence/tool_transcript.json`
- `evidence/revert_trace.json`
- `evidence/benchmark_results.json`
- `evidence/benchmark_report.md`
- `traces/bench_*.json` (15 runs)
- `traces/demo_trace.json`
- `seeded_bugs/patches/*.patch`

## 300-word reflection

This assessment focuses on making code changes accountable rather than merely generating plausible code. The implementation separates repository access, patch planning, review, execution, and verification. Each tool resolves paths against one workspace root. This reduces the chance that a malformed path or symbolic link can redirect a read or write outside the permitted repository. Patch application also rejects test-file destinations, so the agent cannot make a broken implementation appear correct by weakening its tests.

The agent follows a reproduce–inspect–patch–verify loop. It begins by running the existing test suite, uses repository search and numbered source reads to narrow the fault, and asks a deterministic planner for small candidate patches. A reviewer checks scope and diff size before a patch is applied. Every candidate is followed by a fresh test run. A successful exit code is the only acceptance condition. When verification fails, the agent restores the touched source files to their pre-edit bytes before considering another hypothesis. The loop is capped at six edits to prevent uncontrolled retries.

The benchmark covers off-by-one logic, a wrong branch condition, a missing null check, incorrect currency rounding, and a broken import. Each bug class is run three times from a clean committed fixture. The traces make tool calls, observations, reviewer decisions, accepted edits, and reverts auditable. An unresolved import case is retained because its missing SDK has no matching implementation in the repository. Stopping is safer than guessing whether an unavailable dependency should be installed or replaced.

The planner is intentionally model-free to keep the assessment reproducible and free of API credentials. This is also its main limitation: its repair strategies cover common patterns rather than arbitrary program semantics. A future version could add a local model or approved LLM planner while keeping the same constrained tools, reviewer, sandbox, test gate, edit cap, and trace format. The sandbox configuration disables networking, limits resources, and exposes only the workspace as writable. The benchmark used a local-process fallback in environments without Docker; full isolation must be verified on a Docker-enabled machine.

## Limitations and safe-use notes

- This is an educational assessment agent, not an unattended production code repair service.
- The deterministic planner only recognizes a limited set of common bug patterns.
- The local fallback is weaker than Docker isolation; use Docker for final assessment evidence.
- Review and test success do not prove the absence of all defects. Inspect the final diff before merging.
- Never mount credentials, private keys, or unrelated host directories into the sandbox.
