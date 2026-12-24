# Design and implementation notes

## Tool contracts

| Tool | Input | Safety behavior |
|---|---|---|
| `grep_repo(pattern, glob, max_hits)` | regex and relative glob | ignores escaping symlinks; rejects absolute and parent-traversal globs |
| `read_span(path, start, end)` | workspace-relative path and line range | resolves and validates path; limits span length |
| `apply_patch(diff)` | unified diff | validates source/destination paths, denies tests, runs `git apply --check` before apply |
| `run_tests(target, timeout)` | optional in-workspace pytest target | Docker isolation when available; bounded local fallback only for development |
| `revert` behavior | snapshot of files touched by candidate | restores only touched files, preserving unrelated user changes |

## State and termination

Each run has an append-only in-memory trace containing goal, tool calls, reviewer decisions, hypothesis descriptions, observations, accept/revert events, and stop reasons. The loop terminates when tests are green, no evidence-backed candidate exists, the edit budget is exhausted, or the step budget is reached. No hidden persistent memory or credentials are used.

## Failure policy

A tool error is treated as an observation, not as proof that a source-code edit is needed. In particular, a missing import is repaired only when exactly one in-repository definition of the imported symbol is found. A missing external dependency without a local definition results in a clean stop and diagnosis.
