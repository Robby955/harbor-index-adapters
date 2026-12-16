# CMT-Benchmark offline evaluation

Tested the 50 indexed problems in [v2.1.0](https://huggingface.co/datasets/CMTBenchmark/cmt_benchmark/tree/35e1697c9ae50f7eba63762113aeb6d98964f245) with [Harbor 0.28.0](https://github.com/harbor-framework/harbor/commit/3fec2719c2e0e4270e55d771df5898557eeba9c0). These checks used Docker on arm64. Model parity remains pending.

- All 50 oracle tasks earned 1 with zero errors or retries. See the [Harbor result](oracle-result.json), [per-task audit](oracle.json) and [terminal summary](oracle.png).
- All five blank controls earned 0 with zero errors or retries. See the [Harbor result](nop-result.json), [per-task audit](nop.json) and [terminal summary](nop.png).
- All 50 model IDs and message lists matched in the [request hashes](request-check.json).
- The [upstream scorer](original-compare.json) and [isolated worker](safe-compare.json) returned identical statuses on 1,050 inputs.

The oracle wrote the exact reference bytes to the artifact path. The negative controls submitted no file for indices 1, 4, 9, 16 and 37. The job results are unmodified Harbor summaries. The PNGs show the corresponding recorded CLI summaries. The [task inventory](tasks.json) binds the run to the generated task digests.

The request check captured the original runner’s model ID and messages in a network-disabled container. It compared these with the Harbor agent’s request before inference. Provider settings and live responses remain untested.

The grading comparison used the 900 archived responses across 18 model files with their original grading fields, plus all 50 current references, 50 deliberately incorrect answers and 50 unboxed answers. It compares machine statuses before human review. The [paper](https://arxiv.org/abs/2510.05228) reported a narrower final evaluation of 17 models. The [source manifest](cmt-sources.json) identifies the upstream revisions.

Run these commands from the adapter directory with Harbor on PATH. The first command generates the tasks using the pinned releases.

```sh
uv run --frozen cmt-benchmark --output-dir datasets/cmt-benchmark
harbor run -c run_cmt-benchmark.yaml --jobs-dir jobs --job-name cmt-oracle
harbor run -p datasets/cmt-benchmark -i cmt-001 -i cmt-004 -i cmt-009 -i cmt-016 -i cmt-037 -a nop -n 2 --max-retries 0 --jobs-dir jobs --job-name cmt-nop
```
