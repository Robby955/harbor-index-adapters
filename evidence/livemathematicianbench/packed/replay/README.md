# Offline replay of saved LiveMathematicianBench submissions

All 701 rewards matched after moving the answer key from the verifier image into each task's verifier environment. The original model calls used the previous task definitions. This replay used their exact saved answer bytes. It made zero model calls.

| Source | Round 1 | Round 2 | Round 3 | Matching rewards |
|---|---:|---:|---:|---:|
| Original evaluator submissions | 54/116 | 49/116 | 53/116 | 348/348 |
| Harbor submissions | 48/116 | 52/116 | 51/116 | 348/348 |
| Separate Codex sanity check | 1/5 | — | — | 5/5 |

[Per-response hashes and scores](replay.csv) · [Inputs, totals and controls](summary.json) · [Task package hashes](manifest.json)

The script checks the content digest of each unpacked task and verifies that all 116 have identical verifier files. It matches each archived response to its task, source and round, checks its SHA-256 against the published record, and supplies the task's `GOLD_LETTER` to the unchanged `test.sh` from the revised package. Each answer gets a fresh verifier process and reward file in one read-only, network-disabled Docker container. The shared tests are mounted read-only. The replay checks scoring. The separate Harbor oracle run checks package loading and verifier startup.

All 696 parity responses contain a single valid boxed letter. The saved Codex answer for `lmb-2606-27066v1-alt1` starts with byte `08` followed by `oxed{C}`. It scored zero again. The correct letter is A. A separate control confirms that byte `08` followed by `oxed{A}` also scores zero, while literal `\boxed{A}` and plain `A` each score one. Using B as the key changes the literal A score to zero. Missing and invalid keys stop the verifier without writing a reward.

## Reproduce

Use Python 3.11 or later and Docker. Run the commands from this directory. Put the revised 116 unpacked or regenerated task directories under `inputs/livemathematicianbench/`, with one folder per task matching [the manifest](manifest.json). The adapter's default June split produces these files. The commands below fetch the [paired responses](https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/tree/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/june-116) and [Codex records](https://github.com/Robby955/harbor-index-adapters/tree/cba47d044ead1286fc2023c1e8706c526fc7a209/evidence/livemathematicianbench/codex/trials). Skip downloads for inputs already present.

```sh
set -eu
mkdir -p inputs/codex/trials
parity=https://huggingface.co/datasets/TrickyRex/livemathematicianbench-parity-experiments/resolve/1c8b1006b89c322985e32c028e4bc26e3172f926/adapters/livemathematicianbench/june-116
codex=https://raw.githubusercontent.com/Robby955/harbor-index-adapters/cba47d044ead1286fc2023c1e8706c526fc7a209/evidence/livemathematicianbench/codex/trials
curl -fsSL "$parity/measurements.csv" -o inputs/measurements.csv
for round in round1 round2 round3; do
  folder="harbor_parity/$round"
  mkdir -p "inputs/$folder"
  curl -fsSL "$parity/$folder/final-answers.zip" -o "inputs/$folder/final-answers.zip"
done
for id in 12181v2-alt1 12659v1-alt1 13199v1-alt1 27066v1-alt1 28211v1-orig; do
  file="lmb-2606-$id.json"
  curl -fsSL "$codex/$file" -o "inputs/codex/trials/$file"
done
docker pull python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
```

The following steps work offline and require no API credentials.

```sh
python3 replay.py inputs/livemathematicianbench manifest.json inputs inputs/codex regenerated
cmp summary.json regenerated/summary.json
cmp replay.csv regenerated/replay.csv
```
