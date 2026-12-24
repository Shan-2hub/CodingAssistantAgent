# Validation status (packaged build)

- Core project tests: **6 passed** (`python -m pytest -q`).
- The five seeded bug fixtures and 15-run benchmark driver are included (`python benchmark.py`).
- Structured traces and patch artifacts currently included are partial execution evidence from development; they are not represented as a completed 15/15 benchmark.
- Docker is not available in the packaging environment. The Dockerfile and `sandbox.sh` are included, but the isolated container run must be executed on a Docker-enabled machine to produce final sandbox evidence.

For final assessment evidence, run `python benchmark.py` and `./sandbox.sh` (or the documented Docker Desktop equivalent), then retain the generated results and traces.
