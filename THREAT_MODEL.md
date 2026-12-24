# Sandbox restrictions and threats prevented

| Restriction | Threat reduced / prevented |
|---|---|
| `--network none` | Prevents test code from exfiltrating data or downloading payloads over the network. |
| Project mounted `:ro` | Prevents generated code from modifying the agent implementation, configuration, and host-side source assets. |
| Only `runs/`, `traces/`, and `artifacts/` mounted `:rw` | Limits persistent writes to designated workspace/evidence folders; no host home directory or root filesystem is mounted. |
| `--read-only` container root filesystem | Prevents writes to the container image filesystem outside explicitly mounted writable paths and `/tmp`. |
| `--cpus 1` | Limits runaway CPU use. |
| `--memory 1g` | Limits memory exhaustion. |
| `--pids-limit 128` | Limits fork bombs and uncontrolled process creation. |
| `timeout=180` for pytest | Stops tests that hang or run indefinitely. |
| Path validation + symlink rejection | Prevents `../`, absolute-path, and symlink traversal outside the selected workspace. |
| Test files immutable to `apply_patch` + reviewer | Prevents the agent from making tests pass by changing the expected behavior. |
| Six-edit cap + rollback | Bounds repeated speculative changes and restores the workspace after failed verification. |
| `no-new-privileges` | Prevents processes from gaining additional Linux privileges through setuid/setgid execution. |

The Docker command mounts the project read-only and mounts only the designated evidence/run directories writable. The mutable repository copies are created below `runs/workspaces/`; the agent cannot write to arbitrary host paths through its repository tools.
