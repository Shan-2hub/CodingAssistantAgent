#!/usr/bin/env sh
# Run the full agent and benchmark in a restricted container.
set -eu
cd "$(dirname "$0")"
mkdir -p runs traces artifacts
chmod 0777 runs traces artifacts
IMAGE="topic9-coding-assistant:local"
docker build -t "$IMAGE" .
USER_ID="$(id -u):$(id -g)"
docker run --rm \
  --network none \
  --cpus 1 --memory 1g --pids-limit 128 \
  --read-only --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --user "$USER_ID" \
  -v "$PWD:/project:ro" \
  -v "$PWD/runs:/project/runs:rw" \
  -v "$PWD/traces:/project/traces:rw" \
  -v "$PWD/artifacts:/project/artifacts:rw" \
  -w /project "$IMAGE"
