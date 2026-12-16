# CMT-Benchmark

## Overview

This work in progress converts all 50 [CMT-Benchmark v2.1.0 problems](https://huggingface.co/datasets/CMTBenchmark/cmt_benchmark/tree/35e1697c9ae50f7eba63762113aeb6d98964f245). The [oracle and control results](https://github.com/Robby955/harbor-index-adapters/tree/98c7ad6d1fea2a5ef08a29bc6a338fd2aae2195f) cover local Docker runs. Model parity and the treatment of ungraded answers are pending.

From this directory, with uv, Docker and Harbor 0.28.0 installed, run the following commands.

```sh
uv run --frozen cmt-benchmark --output-dir datasets/cmt-benchmark
harbor run -c run_cmt-benchmark.yaml
```

All 50 reference answers earned 1. Five no-answer controls earned 0. The verifier records parsing failures separately from incorrect answers. The [original study](https://arxiv.org/abs/2510.05228) used human review for some parsing failures.
