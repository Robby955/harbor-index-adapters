# CMT-Benchmark archive checks

I used the [Harbor 0.28.0 publisher](https://github.com/harbor-framework/harbor/blob/3fec2719c2e0e4270e55d771df5898557eeba9c0/src/harbor/publisher/publisher.py#L142-L160) to pack and extract the [dataset files](https://github.com/Robby955/harbor-datasets/tree/cc5795a6e5967e0ffae333a3df2097e0b111d23e/datasets/cmt-benchmark) locally. Every archived file had modification time zero. These checks exercise the archive format before registry publication.

- [Oracle](oracle.json) earned 1 on 50/50 tasks. [No-answer controls](nop.json) earned 0 on 5/5. Both jobs finished without exceptions or retries.
- [Codex with the updated task digests](codex/README.md) returned five valid rewards and 1 correct. The separate CLI checks are excluded from parity.
- [Task digests and archives](tasks.json) identify the tested packages. [Manifest changes](digests.json) map the previous and current digests.

[The two-image test](cache/README.md) demonstrates one reference being reused across two builds, then verifies the fix. All 50 references keep the same bytes. Each source file has a distinct path. The Dockerfile moves it to the original location inside the image. The [earlier replay](../revision/fidelity/REPLAY.md) used the same worker and controller. The [formatting sensitivity check](formatting.json) is diagnostic only. The published comparison uses the unedited responses.

## Repeat the package checks

Use Python 3.13, [Harbor at 3fec271](https://github.com/harbor-framework/harbor/tree/3fec2719c2e0e4270e55d771df5898557eeba9c0) and Docker. Set `DATASETS` to the absolute path of the `datasets` directory in [PR #375 at cc5795a](https://github.com/Robby955/harbor-datasets/tree/cc5795a6e5967e0ffae333a3df2097e0b111d23e/datasets). Run the following commands in a clean copy of this evidence directory. The oracle and blank controls use no model API.

```sh
python roundtrip.py "$DATASETS/cmt-benchmark" tasks tasks.json
harbor run -p tasks -a oracle -n 4 --no-force-build --max-retries 0
harbor run -p tasks -i cmt-001 -i cmt-004 -i cmt-009 -i cmt-016 -i cmt-037 -a nop -n 3 --no-force-build --max-retries 0
```

The terminal excerpts and images come from the recorded local runs. Docker versions and concurrency can affect whether the original cache problem reproduces.
