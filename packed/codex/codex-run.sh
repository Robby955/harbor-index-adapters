#!/bin/bash
set -eu
umask 077
export HARBOR_TELEMETRY=0 LITELLM_LOCAL_MODEL_COST_MAP=True
job=$1
dataset=$2
shift 2
test ! -e "jobs/$job"
harbor run -p "$dataset" -a codex -m openrouter/openai/gpt-5.4-mini --api-key-name OPENROUTER_API_KEY --base-url https://openrouter.ai/api/v1 --ak version=0.171.0 --ak reasoning_effort=medium --ak web_search=disabled --mounts "$(cat mounts.json)" --allow-agent-host openrouter.ai --max-retries 0 -n 3 --jobs-dir jobs --job-name "$job" --no-force-build "$@"
