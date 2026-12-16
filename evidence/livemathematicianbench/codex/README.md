# LiveMathematicianBench with the standard Codex CLI

[Adapter PR #101](https://github.com/harbor-index/adapters/pull/101) · [Run totals](result.json)

Codex 0.171.0 submitted answers on all five sanity tasks on December 16, 2026. All five received valid rewards from separate offline verifiers. One was correct. No trial raised an exception or retried. Harbor reported USD 0.08790210 in estimated usage. This checks the installed agent path. These additional Codex runs do not enter the paired comparison.

| Task and record | Reward |
|---|---:|
| [lmb-2606-12181v2-alt1](trials/lmb-2606-12181v2-alt1.json) | 1 |
| [lmb-2606-12659v1-alt1](trials/lmb-2606-12659v1-alt1.json) | 0 |
| [lmb-2606-13199v1-alt1](trials/lmb-2606-13199v1-alt1.json) | 0 |
| [lmb-2606-27066v1-alt1](trials/lmb-2606-27066v1-alt1.json) | 0 |
| [lmb-2606-28211v1-orig](trials/lmb-2606-28211v1-orig.json) | 0 |

On task 27066 the submission starts with a backspace byte (hex 08) followed by `oxed{C}`. JSON escapes the byte as `\b`. The verifier received the original bytes and gave zero.

Each trial JSON includes the final submission, its SHA-256, the task lock digest, token counts and reward. Re-encode the parsed `answer` string as UTF-8 without adding a newline to verify its hash. No agent traces, credentials, machine paths or provider IDs are included.

## Environment

The host ran Docker with Linux arm64 containers and [Harbor 0.28.0](https://github.com/harbor-framework/harbor/tree/3fec2719c2e0e4270e55d771df5898557eeba9c0). It provided only two extra read-only executable bind mounts, `/usr/local/bin/codex` and `/usr/local/bin/rg`. Both came from the pinned npm distribution. The setup script checks its SHA-512 before extracting the executables. Harbor [checks the installed version](https://github.com/harbor-framework/harbor/blob/3fec2719c2e0e4270e55d771df5898557eeba9c0/src/harbor/agents/installed/codex.py#L715-L718) before attempting installation.

The task definitions retain `no-network`. Only the agent phase adds `openrouter.ai` for model requests. The separate verifier stays offline. Web search is disabled. The agent has no additional mount of the dataset, verifier or solution files.

## Reproduce

Use a clean copy of this directory with the scripts, Docker and uv. Set `ADAPTER_DIR` to the absolute path of `src/livemathematicianbench` in the reviewed adapter checkout. Run the setup below from this directory. Use `amd64` instead of `arm64` for an x86-64 Linux container. The published binary hashes apply to arm64.

```bash
umask 077
git init -q harbor
git -C harbor fetch --depth=1 https://github.com/harbor-framework/harbor.git 3fec2719c2e0e4270e55d771df5898557eeba9c0
git -C harbor checkout --detach FETCH_HEAD
(cd harbor && uv sync --frozen --no-dev --python 3.13)
export PATH="$PWD/harbor/.venv/bin:$PATH"
uv run --project "$ADAPTER_DIR" --frozen livemathematicianbench --split sanity --output-dir "$PWD/datasets/livemathematicianbench-sanity"
python prepare_cli.py arm64 > mounts.json
```

Set `OPENROUTER_API_KEY` in the host environment. The following commands incur API charges. Keep the local mount file and raw job directories private.

```bash
bash codex-run.sh lmb-cli datasets/livemathematicianbench-sanity
```
