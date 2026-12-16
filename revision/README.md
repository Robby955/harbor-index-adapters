# CMT-Benchmark review checks

These checks use the updated verifier from [dataset 7dc1f28](https://github.com/Robby955/harbor-datasets/tree/7dc1f2873e7525b541101d989d5003f90a6ae524/datasets/cmt-benchmark). Only the controller, worker and task digests changed inside the tasks. See [the initial results](../README.md) for the original run.

| Check | Result |
|---|---|
| [Oracle](oracle.json) and [CLI output](oracle.txt) | All 50 references scored 1, with no errors or retries. |
| [Blank controls](nop.json) | All five scored 0, with no errors or retries. |
| [Standard Codex CLI](codex/README.md) | Five submissions, five valid rewards, one correct. The CLI runs are separate from the paired evaluation. |
| [Replay of saved grades](fidelity/REPLAY.md) | All 310 statuses and rewards matched, including the ten preliminary calls. |
| [Archive comparison](fidelity/archive.json) | All 900 archived outcomes and 150 controls matched the original ledger. |

For the [three review examples](fidelity/README.md), the [revised results](revised-review-controls.jsonl) preserve the upstream outcomes on 001 and 002. A tuple submitted instead of a scalar on 033 now scores zero. All three references pass. The [before and after digests](digests.json) and [task checks](tasks.json) identify the tested versions.

The [original-runner fork](https://github.com/Robby955/cmt_benchmark_data/tree/257c77daaa66bd3e8286bd67820c91d206d72505/harbor-parity) contains the measured scripts. The paired experiment used the initial verifier. Replay used the existing answers without new inference.
