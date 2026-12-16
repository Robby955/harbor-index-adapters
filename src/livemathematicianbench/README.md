# LiveMathematicianBench

## Overview

This adapter converts all 116 questions from the June 2026 hard split of LiveMathematicianBench v7 into Harbor tasks. Each task asks for one of five answer choices. The verifier scores the letter in the submitted file. The full set and the two smaller splits use the same task files for each question.

## What is LiveMathematicianBench?

[He et al.](https://arxiv.org/abs/2604.01754) use recent mathematical research to build questions for evaluating mathematical reasoning. This adapter covers the multiple-choice evaluation in the [June split](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/tree/9484874c918ce53b23f2195a27edcd78361369f9/202606/hard).

The [bench-pool entry](https://harbor-index.github.io/bench-pool/#/b/bp-000402) describes a 177-question hard set. The [v7 release](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/blob/9484874c918ce53b23f2195a27edcd78361369f9/README.md) contains 431 hard questions. I chose June, the latest complete month in that release, to evaluate one monthly set in full. This excludes March (112), April (108) and May (95). Compare these results with the June column only. The overall leaderboard uses all four months.

## Adapter Features

The converter reads the [pinned data file](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/blob/9484874c918ce53b23f2195a27edcd78361369f9/202606/hard/qaEval_202606_ge5_hard.json) and verifies its SHA-256 digest. The [original evaluator](https://github.com/LinyangHe/LiveMathematicianBench/blob/524d8fdc5a987c9d43948ccdbd7d76ba03fbd970/pipeline/scripts/test_qa_accuracy.py) shuffles the choices using seed `20260227`, the source ID and `ge5_hard`. The adapter repeats that shuffle and records the answer letter after shuffling.

The Harbor instruction tells a CLI agent where to save its answer. For the one-turn comparison, `livemathematicianbench.agent:SingleTurnAgent` removes that extra line before sending the original system and user messages. It writes the final response to `/logs/artifacts/answer.txt`. A separate Docker verifier reads the file without network access. It follows the upstream extraction order, beginning with the first boxed letter. The correct letter earns 1. A missing or incorrect answer earns 0.

## Generated Task Structure

For example, the source ID `2606.19742v1::alt1` becomes the following directory.

```text
lmb-2606-19742v1-alt1/
├── task.toml
├── instruction.md
├── environment/Dockerfile
├── solution/solve.sh
└── tests/
    ├── Dockerfile
    ├── grade.py
    └── test.sh
```

The source ID stays in `task.toml`. The reference solution writes the shuffled answer letter. The oracle therefore checks the answer key, file transfer and verifier.

## Run Evaluation / Harness

Run the commands from the adapter directory after creating the task directories below. Use a working Docker daemon and the Harbor CLI.

```bash
harbor run -p datasets/livemathematicianbench -a oracle -n 4 --max-retries 0
harbor run -p datasets/livemathematicianbench-parity -a nop -n 2 --max-retries 0
```

The [oracle job](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/b1185d153cf7700b3246970608fb26446b5e2cbd/adapters/livemathematicianbench/oracle/result.json) earned reward 1 on all 116 tasks. All eight blank controls earned 0.

For a paid single-turn run, set `LMB_API_KEY` in your shell. The profile requires OpenRouter and selects DeepInfra FP8 only, with no fallback. It requires support for the requested parameters, caps the prompt and completion prices at USD 0.20 and 0.60 per million tokens respectively and allows up to 65,536 output tokens. Omitting the profile uses the endpoint defaults.

```bash
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export LMB_BASE_URL=https://openrouter.ai/api/v1
harbor run -p datasets/livemathematicianbench -a livemathematicianbench.agent:SingleTurnAgent \
  -m deepseek/deepseek-v4.1-flash-1214 --ak profile=deepinfra-fp8 -n 4 --max-retries 0
```

Run `harbor run -c run_livemathematicianbench.yaml` for the oracle. To change agents, replace the oracle entry with a commented example in the YAML file. Keep credentials on the host. The task and verifier containers have no network access. Agents that download tools during setup need those tools in the image beforehand.

For a [five-task check with Harbor's built-in DSPy agent](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/648953f7eb022e1c9233881da23e02031e1a564d/adapters/livemathematicianbench/standard-agent/README.md), install Harbor with the `dspy` extra and Deno on the host. Set `OPENROUTER_API_KEY` there. The agent's Python interpreter and the container have different filesystems. Use the file tool to submit the answer.

```bash
harbor run -p datasets/livemathematicianbench-sanity -a dspy-rlm \
  -m openrouter/openai/gpt-4.1-mini --ak working_dir=/workspace \
  --extra-instruction 'Use the provided write_file tool to save /logs/artifacts/answer.txt in the task container before SUBMIT. Python open() writes to a different filesystem.' \
  -n 1 --max-retries 0
```

With this instruction the agent submitted all five files and earned two correct answers. Without it, the same model submitted no files. DeepSeek submitted four files without the extra instruction and had one parse error. These checks use the same offline tasks and separate verifier. They are excluded from the one-turn comparison.

## Usage: Create Task Directories

```bash
uv run --locked livemathematicianbench --output-dir datasets/livemathematicianbench
uv run --locked livemathematicianbench --split parity --output-dir datasets/livemathematicianbench-parity
uv run --locked livemathematicianbench --split sanity --output-dir datasets/livemathematicianbench-sanity
```

The default split is `202606`. To work offline, save the pinned input as `lm/hard-202606.json` and add `--data-dir lm`. Use `--task-ids` to select source IDs or task names within a split. Use separate directories for different splits.

## Comparison with Original Benchmark (Parity)

[Original benchmark](https://github.com/LinyangHe/LiveMathematicianBench) · [Native evaluation code in the adapter fork](https://github.com/Robby955/harbor-index-adapters/blob/21b71edf77598e867baee043af0b312987690da2/evidence/livemathematicianbench/proof/native.py) · [Adapter PR](https://github.com/harbor-index/adapters/pull/101) · [Dataset PR](https://github.com/harbor-framework/harbor-datasets/pull/371) · [Parity PR](https://huggingface.co/datasets/harborframework/parity-experiments/discussions/368) · [Experiment files](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/tree/b1185d153cf7700b3246970608fb26446b5e2cbd/adapters/livemathematicianbench)

The [selection](https://github.com/Robby955/harbor-index-adapters/blob/21b71edf77598e867baee043af0b312987690da2/evidence/livemathematicianbench/selection.json) was fixed before any model calls. The converter sorts by prompt length, breaks ties by source ID, then splits the questions into four groups of 29. Within each group it ranks the IDs by the SHA-256 hash of `lmb-v7:` followed by the ID. The first two questions per group form the comparison set. Five different questions were used for [preliminary checks](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/648953f7eb022e1c9233881da23e02031e1a564d/adapters/livemathematicianbench/sanity/README.md).

| Agent | Model | Metric | Runs | Dataset Size | Original (mean ± SEM) | Harbor (mean ± SEM) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| lmb-single-turn@0.1.0 | deepseek/deepseek-v4.1-flash-1214 | Accuracy (%) | 3 | 8/116 (6.90%) | 33.3333 ± 4.1667 | 41.6667 ± 4.1667 |

Native scores were 3/8, 2/8 and 3/8. Harbor scores were 3/8, 4/8 and 3/8. The ranges meet at 37.5%. The two disagreements came from different letters in round two. Both graders agreed on all 48 saved responses. The sample SEM uses the three round accuracies on each side. It describes variation on the same eight questions.

To verify the published records without making model calls, run the following commands in a fresh directory.

```bash
hf download TrickyRex/livemathematicianbench-parity-experiments \
  --repo-type dataset --revision b1185d153cf7700b3246970608fb26446b5e2cbd \
  --include 'adapters/livemathematicianbench/*' --local-dir evidence
cd evidence/adapters/livemathematicianbench
python3 check_results.py
```

To reproduce both sides, continue from the directory above. The [paired runner](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/b1185d153cf7700b3246970608fb26446b5e2cbd/adapters/livemathematicianbench/README.md) reads a private OpenRouter key from `~/.config/openrouter/api-key`. The loop makes paid calls. Review each phase before continuing.

```bash
cd reproduction
bash prepare.sh
export PYTHONPATH="$PWD/adapters/src/livemathematicianbench/src:$PWD/proof:$PWD/independent/current"
export HARBOR_TELEMETRY=0 PYTHONDONTWRITEBYTECODE=1
set -e
for phase in sanity round1 round2 round3; do
  bash independent/current/pair.sh "$phase"
  independent/harbor-main/.venv/bin/python independent/current/wait_pair.py "$phase"
done
```

## Notes & Caveats

- The comparison ran independently before maintainer confirmation. The native runner loads seven functions from the pinned source and replaces the Azure connection setup. Both paths used OpenRouter with DeepInfra FP8, medium reasoning effort requested, a 65,536-token output limit and a 600-second HTTP timeout. The outgoing requests matched for every pair. The upstream defaults allow eight attempts for retryable errors and 120 seconds per request. Both sides used one attempt and 600 seconds per request. Ten of the first 48 measurement calls took longer than 120 seconds.
- Three rate-limited sanity calls returned no answers. Only those calls were repeated. All 48 measurement calls completed on the first attempt. They cost USD 0.1051 in total.
- The upstream fallback patterns can extract an unboxed letter. The verifier preserves that behavior and rejects non-regular files, invalid UTF-8 and answers over 4 MiB.
- Membership follows the June data file, including `2607.00123v1::orig` and `2607.00181v1::orig`. The shared evidence repository was over its file limit, so the parity PR links to a verified public mirror.

## Installation / Prerequisites

Task generation requires Python 3.11 or later and uv. Docker is required to run the tasks. The comparison used Python 3.13.13, [Harbor `main` at `6b3b66f`](https://github.com/harbor-framework/harbor/commit/6b3b66fc9ee9fd28523931a008284630bd07d635) (reports version 0.28.0) and `openai==2.36.0`. The evidence download uses the Hugging Face CLI. For the standalone single-turn agent, set `LMB_BASE_URL` to an HTTPS endpoint and `LMB_API_KEY` on the host. The eight-question comparison used a shared transport. The `deepinfra-fp8` profile now supplies the same routing and output limit directly.

## Troubleshooting

- A digest mismatch means the input bytes differ from the pinned release. Download that exact revision and check the local filename.
- If a destination contains another split, choose a fresh output directory. Regenerate an existing matching split with `--overwrite` only when those files can be replaced.
- An absent API key or invalid host setting stops the agent before grading. The [missing-key control](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/648953f7eb022e1c9233881da23e02031e1a564d/adapters/livemathematicianbench/missing-key/result.json) has no verifier result.
- If a call fails, check the trial exception and the saved answer before interpreting a zero. The paired runner stops on incomplete results. Keep every scored response.

## Citation

```bibtex
@misc{he2026livemathematicianbenchlivebenchmarkresearchlevel,
      title={LiveMathematicianBench: A Live Benchmark for Research-Level Mathematical Reasoning with Proof Sketches},
      author={Linyang He and Qiyao Yu and Hanze Dong and Baohao Liao and Xinxing Xu and Micah Goldblum and Jiang Bian and Nima Mesgarani},
      year={2026},
      eprint={2604.01754},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2604.01754},
}
```

## Authors & Contributions

Linyang He, Qiyao Yu, Hanze Dong, Baohao Liao, Xinxing Xu, Micah Goldblum, Jiang Bian and Nima Mesgarani created LiveMathematicianBench. The [source data](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606) are distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Rob Sneiderman contributed the Harbor conversion, one-turn agent, verifier and comparison runs.
