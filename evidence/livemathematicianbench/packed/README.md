# LiveMathematicianBench archive checks

I used the [Harbor 0.28.0 publisher](https://github.com/harbor-framework/harbor/blob/3fec2719c2e0e4270e55d771df5898557eeba9c0/src/harbor/publisher/publisher.py#L142-L160) to pack and extract the [dataset files](https://github.com/Robby955/harbor-datasets/tree/89582554d29aa3c8f83922a6db607ccd29fa86d1/datasets/livemathematicianbench) locally. Every archived file had modification time zero. These checks exercise the archive format before registry publication.

- [Oracle](oracle.json) earned 1 on 116/116 tasks. [No-answer controls](nop.json) earned 0 on 8/8. Both jobs finished without exceptions or retries.
- [Codex with the updated task digests](codex/README.md) returned five valid rewards and 2 correct. The separate CLI checks are excluded from parity.
- [Task digests and archives](tasks.json) identify the tested packages. [Manifest changes](digests.json) map the previous and current digests.

Every task has identical verifier build inputs. Harbor supplies the shuffled letter only to the separate verifier at execution. [Replay](replay/README.md) reproduced all 696 paired scores and all five earlier Codex scores from the saved answers. The paired comparison used the previous verifier packaging.

## Repeat the package checks

Use Python 3.13, [Harbor at 3fec271](https://github.com/harbor-framework/harbor/tree/3fec2719c2e0e4270e55d771df5898557eeba9c0) and Docker. Set `DATASETS` to the absolute path of the `datasets` directory in [PR #371 at 8958255](https://github.com/Robby955/harbor-datasets/tree/89582554d29aa3c8f83922a6db607ccd29fa86d1/datasets). Run the following commands in a clean copy of this evidence directory. The oracle and blank controls use no model API.

```sh
python roundtrip.py "$DATASETS/livemathematicianbench" tasks tasks.json
python roundtrip.py "$DATASETS/livemathematicianbench-parity" pilot pilot.json
harbor run -p tasks -a oracle -n 8 --no-force-build --max-retries 0
harbor run -p pilot -a nop -n 8 --no-force-build --max-retries 0
```

The terminal excerpts and images come from the recorded local runs. Docker versions and concurrency can affect whether the original cache problem reproduces.
