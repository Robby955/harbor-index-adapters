# CMT-Benchmark revised verifier

The revised verifier reproduced all 310 recorded statuses and rewards. This was a replay of existing evidence with no new inference. The [original review controls](README.md) explain the distinction between upstream matching behavior and a failed comparison.

| Phase | Correct | Incorrect | Ungraded | Missing | Total |
|---|---:|---:|---:|---:|---:|
| Native rounds 1–3 | 78 | 60 | 12 | 0 | 150 |
| Harbor rounds 1–3 | 74 | 62 | 12 | 2 | 150 |
| Native sanity | 1 | 3 | 1 | 0 | 5 |
| Harbor sanity | 2 | 3 | 0 | 0 | 5 |

[Per-call results](replay.json) include 298 submitted parity answers, two absent answer files and ten sanity answers. The two additional 033 controls verify that the reference earns 1 and `\boxed{(a,c)}` now returns `ungraded` with reward 0. They are excluded from the table.

The script checks answer hashes against the call record and both archived grades, verifies that the two archived grades agree, and compares the new result against both. Each case runs the submitted `test.sh` with a fresh grading process inside one offline container. The script verifies that all 50 tasks share the eight image files listed in the results and supplies each task's own reference.

A [separate comparison](archive.json) reproduced all 1,050 statuses in the original evaluator ledger. Of 900 archived answers, 95 were correct, 707 incorrect and 98 ungraded. All 50 references scored correct, all 50 deliberately incorrect answers scored incorrect and all 50 unboxed answers were ungraded. This check calls the revised worker's scoring function directly in batches of 75, reusing imports. The complete serialized list of names, question indices and statuses matched the frozen ledger byte for byte.

## Reproduce

Use Python 3.11+ and Docker. Place the revised [#375 dataset](https://github.com/harbor-framework/harbor-datasets/pull/375) at `datasets/cmt-benchmark`. Check that `cmt-000/tests/worker.py` has SHA-256 `ef26469e2c7db480f4f653c70063937c1dd1a517cf6aa4ac3c1edf162d8745f9`.

Download [evidence.zip](https://huggingface.co/datasets/TrickyRex/cmt-benchmark-parity-experiments/resolve/cdddb1d851aa1901a0afd9dbe5a890f46ac1f4d7/adapters/cmt-benchmark/evidence.zip), [original-compare.json](https://huggingface.co/datasets/TrickyRex/cmt-benchmark-parity-experiments/resolve/cdddb1d851aa1901a0afd9dbe5a890f46ac1f4d7/adapters/cmt-benchmark/oracle/original-compare.json) and the pinned [query_results directory](https://github.com/JamesRoggeveen/cmt_benchmark_data/tree/c1141831af337724a4a47f66f2410c525c861b66/query_results) alongside these scripts. The [manifest](archive-sources.json) pins the 18 prediction files by Git blob ID. Build the image with network access, then run both checks offline.

```sh
docker build --provenance=false -t cmt-audit:revised-v210 datasets/cmt-benchmark/cmt-000/tests
python -IB replay.py datasets/cmt-benchmark evidence.zip > replay-check.json
cmp replay-check.json replay.json
python -IB archive.py query_results datasets/cmt-benchmark original-compare.json > archive-check.json
cmp archive-check.json archive.json
```
