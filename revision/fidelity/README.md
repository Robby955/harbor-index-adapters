# CMT-Benchmark grading checks

The [revised verifier replay](REPLAY.md) covers all 310 recorded calls and a separate 1,050-case comparison. The checks below reproduce the findings on the original submission.

The initial submission used [dataset 1cc8228](https://github.com/Robby955/harbor-datasets/tree/1cc8228fc127c60e7dbdb9434153affd15d720ee/datasets/cmt-benchmark) and [adapter 3b02e8b](https://github.com/Robby955/harbor-index-adapters/tree/3b02e8b7e3e94b2f8ff506e7400f63c49138cec8/src/cmt-benchmark). Each reference answer passed on both paths. The [raw inputs and outcomes](example-trials.jsonl) include the exact spelling of each control. The checks use the [upstream evaluator](https://github.com/JamesRoggeveen/cmt_benchmark_data/blob/c1141831af337724a4a47f66f2410c525c861b66/scripts/evaluate.py#L50-L85) and the submitted verifier's original `test.sh` in separate offline containers.

| Control | Upstream | Submitted verifier | Cause |
|---|---|---|---|
| [001](https://github.com/harbor-framework/harbor-datasets/pull/375#discussion_r4950884372) Repeat the up-spin density and omit the down-spin term | Correct | 1 | [Each row needs any match](https://github.com/JamesRoggeveen/cmt_benchmark_data/blob/c1141831af337724a4a47f66f2410c525c861b66/src/cmtbench/evaluator.py#L97-L105). Both rows reuse the same reference. |
| [002](https://github.com/harbor-framework/harbor-datasets/pull/375#discussion_r4950884352) Reverse all six corner pairs | Incorrect | 0 | [Sorting by x alone](https://github.com/JamesRoggeveen/cmt_benchmark_data/blob/c1141831af337724a4a47f66f2410c525c861b66/src/cmtbench/evaluator.py#L118-L158) leaves tied points in their input order. |
| [033](https://github.com/harbor-framework/harbor-datasets/pull/375#discussion_r4950884385) Submit `\boxed{(a,c)}` | `Error expanding expressions` | Worker exited without a reward | [Subtracting a symbol from a tuple](https://github.com/JamesRoggeveen/cmt_benchmark_data/blob/c1141831af337724a4a47f66f2410c525c861b66/src/cmtbench/evaluator.py#L98-L110) fails. The [original worker](https://github.com/Robby955/harbor-index-adapters/blob/3b02e8b7e3e94b2f8ff506e7400f63c49138cec8/src/cmt-benchmark/src/cmt_benchmark/task-template/tests/worker.py#L103-L110) raised an exception. |

### Measured answers

Both graders reproduced all 18 recorded statuses for these tasks across three rounds per side. The two preliminary answers for 001 also matched. The three reported control failures did not occur on these 20 responses.

- 001 had six incorrect answers in the main rounds. All offered four terms instead of two.
- 002 had six ungraded answers before the ordering check. The [numeric parser](https://github.com/JamesRoggeveen/cmt_benchmark_data/blob/c1141831af337724a4a47f66f2410c525c861b66/src/cmtbench/parser.py#L887-L930) expects Python literals. On separate diagnostic copies, replacing LaTeX backslash-space with spaces made five pass. Removing `\left` and `\right` as well made all six pass on both paths.
- 033 had six incorrect answers with semicolon-separated choices a and c. None produced a tuple error.

No normalization, replacement, or manual scoring was applied to the published answers. The first two behaviors are part of the [pinned benchmark scoring rules](https://github.com/harbor-index/adapters/blob/14a4abbc33abcbb2eb39609e03a99eeff6565a9c/AGENTS.md#L105-L106). Treating a failed comparison as an ungraded submission is a separate verifier decision.

### Reproduce

Download the [frozen parity archive](https://huggingface.co/datasets/TrickyRex/cmt-benchmark-parity-experiments/resolve/cdddb1d851aa1901a0afd9dbe5a890f46ac1f4d7/adapters/cmt-benchmark/evidence.zip) and [reproduction directory](https://huggingface.co/datasets/TrickyRex/cmt-benchmark-parity-experiments/tree/cdddb1d851aa1901a0afd9dbe5a890f46ac1f4d7/adapters/cmt-benchmark/reproduction) next to `reproduce.py`. Complete the [offline preparation steps](https://huggingface.co/datasets/TrickyRex/cmt-benchmark-parity-experiments/blob/cdddb1d851aa1901a0afd9dbe5a890f46ac1f4d7/adapters/cmt-benchmark/reproduction/RUN.md#prepare-without-inference) through `python prepare.py`. This first setup needs internet access for sources and images. Then run with Python 3.11+ and Docker.

```sh
python -IB reproduce.py reproduction evidence.zip > replay.jsonl
cmp replay.jsonl example-trials.jsonl
```

This replay verifies source, verifier and answer hashes. It requires no inference or credentials. It intentionally checks the initial submission, including its missing reward on the synthetic 033 input.
