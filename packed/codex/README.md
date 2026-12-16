# CMT-Benchmark with the standard Codex CLI

[Adapter PR #110](https://github.com/harbor-index/adapters/pull/110) · [Run totals](result.json)

Codex 0.171.0 submitted answers for five sanity tasks unpacked from Harbor publisher archives. All five received valid rewards from separate offline verifiers. Codex answered 1 of 5 correctly, with no errors or retries. Harbor estimated USD 0.05696010 in usage. The trials ran from 2026-12-16 23:20:53 to 2026-12-16 23:22:07 UTC.

The [earlier check](https://github.com/Robby955/harbor-index-adapters/blob/9c66fc4a584b1d1270773e8ba1742d7a7900d920/revision/codex/README.md) used the same five questions with different task digests and scored 1/5. These are fresh model calls. Both checks are separate from the paired comparison. Five trials test the installed agent path and provide little information about changes in accuracy.

| Task and record | Reward |
|---|---:|
| [cmt-001](trials/cmt-001.json) | 0 |
| [cmt-004](trials/cmt-004.json) | 1 |
| [cmt-009](trials/cmt-009.json) | 0 |
| [cmt-016](trials/cmt-016.json) | 0 |
| [cmt-037](trials/cmt-037.json) | 0 |

Each trial JSON includes the final submission, its SHA-256, the task lock digest, the source archive SHA-256, token counts and reward. Re-encode the parsed `answer` string as UTF-8 without adding a newline to verify its hash. No agent traces, credentials, machine paths or provider IDs are included.

## Environment

The host ran Docker with Linux arm64 containers and [Harbor 0.28.0](https://github.com/harbor-framework/harbor/tree/3fec2719c2e0e4270e55d771df5898557eeba9c0). It provided only two extra read-only executable bind mounts, `/usr/local/bin/codex` and `/usr/local/bin/rg`. Both came from the pinned npm distribution. The setup script checks its SHA-512 before extracting the executables. Harbor [checks the installed version](https://github.com/harbor-framework/harbor/blob/3fec2719c2e0e4270e55d771df5898557eeba9c0/src/harbor/agents/installed/codex.py#L715-L718) before attempting installation.

The task definitions retain `no-network`. Only the agent phase adds `openrouter.ai` for model requests. The separate verifier stays offline. Web search is disabled. The agent has no additional mount of the dataset, verifier or solution files.

## Reproduce

Use a clean copy of this directory with the scripts, Docker and uv. The commands below regenerate the task files for a fresh run. Check the task digests against the trial records before comparing results. Set `ADAPTER_DIR` to the absolute path of `src/cmt-benchmark` in the reviewed adapter checkout. Run the setup below from this directory. Use `amd64` instead of `arm64` for an x86-64 Linux container. The published binary hashes apply to arm64.

```bash
umask 077
git init -q harbor
git -C harbor fetch --depth=1 https://github.com/harbor-framework/harbor.git 3fec2719c2e0e4270e55d771df5898557eeba9c0
git -C harbor checkout --detach FETCH_HEAD
(cd harbor && uv sync --frozen --no-dev --python 3.13)
export PATH="$PWD/harbor/.venv/bin:$PATH"
uv run --project "$ADAPTER_DIR" --frozen cmt-benchmark --output-dir "$PWD/datasets/cmt-benchmark"
python - <<'PYTHON'
import json
from pathlib import Path
from harbor.cli.add import _scan_for_tasks

tasks = {t.name: t.digest for t in _scan_for_tasks(Path("datasets/cmt-benchmark"))}
records = sorted(Path("trials").glob("*.json"))
if len(records) != 5:
    raise ValueError("Expected five trial records")
for path in records:
    trial = json.loads(path.read_bytes())
    if tasks[trial["task_name"]] != trial["task_digest"]:
        raise ValueError(path.name)
PYTHON
python prepare_cli.py arm64 > mounts.json
```

Set `OPENROUTER_API_KEY` in the host environment. The following commands incur API charges. Keep the local mount file and raw job directories private.

```bash
bash codex-run.sh cmt-cli datasets/cmt-benchmark -i cmt-001 -i cmt-004 -i cmt-009 -i cmt-016 -i cmt-037
```
