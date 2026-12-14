#!/usr/bin/env bash
# From the root of the evidence branch, in a new run directory, with Harbor 0.22.0 installed.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
adapter="$root/src/livemathematicianbench"
proof="$root/evidence/livemathematicianbench/proof"
export PYTHONPATH="$adapter/src:$proof"
export HARBOR_TELEMETRY=0 PYTHONDONTWRITEBYTECODE=1
python3 -c 'import harbor,importlib.metadata as m; assert m.version("harbor")=="0.22.0"; assert m.version("openai")=="2.36.0"'
mkdir "$1"
cd "$1"
mkdir lm
data=https://huggingface.co/datasets/hendrydong/livemath-v7-2603-2606/resolve/9484874c918ce53b23f2195a27edcd78361369f9/202606/hard
curl -fsSL "$data/qaEval_202606_ge5_hard.json" -o lm/hard-202606.json
curl -fsSL "$data/accuracy_test_202606_medium_filter2.json" -o lm/june_eval.json
curl -fsSL https://raw.githubusercontent.com/LinyangHe/LiveMathematicianBench/524d8fdc5a987c9d43948ccdbd7d76ba03fbd970/pipeline/scripts/test_qa_accuracy.py -o lm/test_qa_accuracy.py
for split in 202606 sanity parity; do
    dataset=livemathematicianbench
    if [[ $split != 202606 ]]; then dataset="livemathematicianbench-$split"; fi
    uv run --project "$adapter" --locked livemathematicianbench --data-dir lm --split "$split" --output-dir "datasets/$dataset"
done
python3 "$proof/check.py"
cmp selection.json "$proof/../selection.json"
python3 -m unittest discover -s "$proof" -v
harbor run -p datasets/livemathematicianbench -a oracle -n 7 --jobs-dir jobs --job-name june-oracle
harbor run -p datasets/livemathematicianbench-parity -a nop -n 2 --jobs-dir jobs --job-name control-nop --max-retries 0
harbor run -p datasets/livemathematicianbench-sanity -a replay:ReplayAgent -m offline-letter-replay -n 2 --jobs-dir jobs --job-name control-replay --max-retries 0
python3 "$proof/audit.py"
