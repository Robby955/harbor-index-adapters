# LiveMathematicianBench

## Overview

This adapter converts all 116 questions from the June 2026 hard split of LiveMathematicianBench v7 into Harbor tasks. Each task asks for one of five answer choices. The verifier scores the letter in the submitted file. The full set and the two smaller splits use the same task files for each question.

## What is LiveMathematicianBench?

[He et al.](https://arxiv.org/abs/2604.01754) use recent mathematical research to build questions for evaluating mathematical reasoning. This adapter covers the multiple-choice evaluation in the [June split](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/tree/9484874c918ce53b23f2195a27edcd78361369f9/202606/hard).

The [bench-pool entry](https://harbor-index.github.io/bench-pool/#/b/bp-000402) describes a 177-question hard set. The [v7 release](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/blob/9484874c918ce53b23f2195a27edcd78361369f9/README.md) contains 431 hard questions. I chose June, the latest complete month in that release, to evaluate one monthly set in full. This excludes March (112), April (108) and May (95). Compare these results with the June column only. The overall leaderboard uses all four months.

## Adapter Features

The converter reads the [pinned data file](https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/blob/9484874c918ce53b23f2195a27edcd78361369f9/202606/hard/qaEval_202606_ge5_hard.json) and verifies its SHA-256 digest. The [original evaluator](https://github.com/LinyangHe/LiveMathematicianBench/blob/524d8fdc5a987c9d43948ccdbd7d76ba03fbd970/pipeline/scripts/test_qa_accuracy.py) shuffles the choices using seed `20260227`, the source ID and `ge5_hard`. The adapter repeats that shuffle and records the answer letter after shuffling.

The last line of each Harbor instruction gives the answer path. For the one-turn comparison, `livemathematicianbench.agent:SingleTurnAgent` removes that line before sending the original system and user messages. It writes the final response to `/logs/artifacts/answer.txt`. A separate Docker verifier reads the file without network access. It follows the upstream extraction order, beginning with the first boxed letter. The correct letter earns 1. A missing or incorrect answer earns 0.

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

Run `harbor run -c run_livemathematicianbench.yaml` for the oracle. To change agents, replace the oracle entry with a commented example in the YAML file. Keep credentials on the host. The YAML key `extra_instructions` applies to every agent in a job. Use it only for the DSPy example. Remove it before switching back to `SingleTurnAgent` so the prompt matches the original.

The task and verifier run offline because the answer key is public. The oracle, `SingleTurnAgent` and `dspy-rlm` work with the supplied image. In `harbor run --install-only` checks on `lmb-2606-27329v2-alt1`, both `codex` and `claude-code` failed to download dependencies, and `terminus-2` could not start `tmux`. To try these agents offline, build a separate image with their tools installed in advance. Changing the Dockerfile changes the task digest.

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

[Original benchmark](https://github.com/LinyangHe/LiveMathematicianBench) · [Native evaluation code in the adapter fork](https://github.com/Robby955/harbor-index-adapters/blob/21b71edf77598e867baee043af0b312987690da2/evidence/livemathematicianbench/proof/native.py) · [Adapter PR](https://github.com/harbor-index/adapters/pull/101) · [Dataset PR](https://github.com/harbor-framework/harbor-datasets/pull/371) · [Parity PR](https://huggingface.co/datasets/harborframework/parity-experiments/discussions/368) · [Experiment files](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/tree/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/june-116)

Three paired runs used all 116 June questions. The [earlier eight-question pilot](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/b1185d153cf7700b3246970608fb26446b5e2cbd/adapters/livemathematicianbench/README.md) used two questions per prompt-length quartile. The `--split parity` option reproduces that pilot selection. Use the default split for the full comparison. All 696 answers came from new calls.

| Agent | Model | Metric | Runs | Dataset Size | Original (mean ± SEM) | Harbor (mean ± SEM) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| lmb-single-turn@0.2.0 | deepseek/deepseek-v4.1-flash-1214 | Accuracy (%) | 3 | 116/116 (100%) | 44.8276 ± 1.3168 | 43.3908 ± 1.0361 |

Native scores were 54/116, 49/116, 53/116. Harbor scores were 48/116, 52/116, 51/116. The run ranges overlap. The sample SEM uses three round accuracies per side on the same 116 questions. The paired mean squared difference in round accuracies was 0.00121383 on a 0 to 1 scale.

All 348 pairs had identical outgoing request hashes. Correctness differed on 67 pairs of independently generated answers. When given the same answer, [both graders](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/june-116/crossgrade.json) agreed on all 696 scores. The [measurement calls](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/june-116/measurements.csv) cost USD 1.724116.

To verify the published records without making model calls, run these commands in a fresh directory.

```bash
hf download TrickyRex/livemathematicianbench-parity-experiments \
  --repo-type dataset --revision 1c8b1006b89c322985e32c028e4bc26e3172f926 \
  --include 'adapters/livemathematicianbench/june-116/*' --local-dir evidence
cd evidence/adapters/livemathematicianbench/june-116
python3 check_full.py
```

To reproduce both sides from the same directory, set `LMB_API_KEY` on the host. The preparation step downloads the pinned inputs and checks the generated tasks. The last command makes paid calls.

```bash
(cd reproduction && bash prepare.sh)
bash reproduce.sh
```

## Notes & Caveats

- The comparison is independent. Confirmation of the June scope and agent settings is pending. The native runner loads seven functions from the pinned source and replaces the Azure setup. Both paths use OpenRouter with DeepInfra FP8 only, medium reasoning requested and a 65,536-token output limit. Upstream allows up to eight attempts on retryable errors with a 120-second timeout. Both paths used one attempt and a 600-second HTTP timeout.
- Docker ran out of networks when two Harbor batches overlapped. In round two, ten tasks needed a new container before inference and four needed verification of a saved answer. [Harbor regraded all 116 saved answers](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/june-116/harbor_parity/round2/provenance.json) and reproduced every existing score. Round three restarted before sending a Harbor request. No model response was resampled. Run the Harbor jobs sequentially.
- Three rate-limited calls during the [original sanity check](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/blob/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/sanity/README.md) returned no answers. Only those requests were repeated.
- The upstream fallback patterns can extract an unboxed letter. The verifier preserves that behavior and rejects non-regular files, invalid UTF-8 and answers over 4 MiB.
- Membership follows the June data file, including `2607.00123v1::orig` and `2607.00181v1::orig`. The shared evidence repository was over its file limit, so the parity PR links to a verified public mirror.

## Installation / Prerequisites

Task generation requires Python 3.11 or later and uv. Docker is required to run the tasks. The comparison used Python 3.13.13, [Harbor `main` at `6b3b66f`](https://github.com/harbor-framework/harbor/commit/6b3b66fc9ee9fd28523931a008284630bd07d635) (reports version 0.28.0) and `openai==2.36.0`. The evidence download uses the Hugging Face CLI. For the standalone single-turn agent, set `LMB_BASE_URL` to an HTTPS endpoint and `LMB_API_KEY` on the host. The `deepinfra-fp8` profile supplies the routing and output limit for the full comparison.

## Troubleshooting

- If `SingleTurnAgent` reports an instruction error, remove `--extra-instruction`, `--extra-instruction-path` and their YAML equivalents. Harbor reports this setup error as `AgentAuthenticationError`, skips grading and excludes the trial from the score.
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
