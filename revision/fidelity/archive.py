"""Compare 900 archived predictions and 150 controls with the original status ledger."""

import json
import subprocess
import sys
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path

if not __debug__ or len(sys.argv) != 4:
    raise SystemExit(
        "Usage: python -IB archive.py query_results datasets/cmt-benchmark original-compare.json"
    )
root, tasks, original = map(Path, sys.argv[1:])
pins = json.loads(Path(__file__).with_name("archive-sources.json").read_bytes())
assert pins["commit"] == "c1141831af337724a4a47f66f2410c525c861b66"
assert (
    sha256(original.read_bytes()).hexdigest()
    == "ccfa5c9a26d885db94a44483ad1d115a334256f24ee82484369ee129fff5eb4c"
)
expected = json.loads(original.read_bytes())
cases = []
for index in range(50):
    r = json.loads((tasks / f"cmt-{index:03d}/tests/reference.json").read_bytes())
    assert r["index"] == index
    cases.extend(
        [
            ("reference", r, r["solution"]),
            ("negative", r, r"$\boxed{987654321}$"),
            ("unboxed", r, r["solution"][8:-2]),
        ]
    )
for file, pin in sorted(pins["git_blobs"].items()):
    path = root / Path(file).name
    data = path.read_bytes()
    assert sha1(b"blob %d\0" % len(data) + data).hexdigest() == pin
    records = json.loads(data)
    assert sorted(r["prompt_idx"] for r in records) == list(range(50))
    for r in records:
        ref = {
            "index": r["prompt_idx"],
            "type": r["type"],
            "parameters": r["parameters"],
            "functions": r["function"],
            "solution": r["solution"],
        }
        cases.append((path.stem, ref, r["response"]))
assert len(cases) == len(expected) == 1050
assert [[key, r["index"]] for key, r, answer in cases] == [x[:2] for x in expected]
batch = r"""
import sys,json
sys.path.insert(0,'/opt/cmt')
from worker import score,sp,arithmetic
sp.parsing.parse_expr=arithmetic
print(json.dumps([[key,r['index'],score(r,answer)] for key,r,answer in json.load(sys.stdin)]))
"""
runner = r"""
import json,sys,subprocess
from hashlib import sha256
from pathlib import Path
b,a=json.load(sys.stdin)
out=[]
for i in range(0,len(a),75):
    rows=subprocess.check_output([sys.executable,'-IB','-c',b],input=json.dumps(a[i:i+75]).encode(),timeout=70)
    out.extend(json.loads(rows))
    print('Checked',len(out),file=sys.stderr)
print(json.dumps([sha256(Path('/opt/cmt/worker.py').read_bytes()).hexdigest(),out]))
"""
cmd = [
    "docker",
    "run",
    "--rm",
    "-i",
    "--pull=never",
    "--network=none",
    "--security-opt=no-new-privileges",
    "--read-only",
    "--cap-drop=ALL",
    "--cpus=1",
    "--memory=1g",
    "--pids-limit=64",
    "--user=65534:65534",
    "--env",
    "OPENBLAS_NUM_THREADS=1",
    "--env",
    "OMP_NUM_THREADS=1",
    "cmt-audit:revised-v210",
    "python",
    "-IB",
    "-c",
    runner,
]
worker, actual = json.loads(
    subprocess.check_output(cmd, input=json.dumps([batch, cases]).encode(), timeout=600)
)
assert worker == sha256((tasks / "cmt-000/tests/worker.py").read_bytes()).hexdigest()
assert actual == expected, [
    (a, e) for a, e in zip(actual, expected, strict=True) if a != e
][:5]
result = {
    "worker_sha256": worker,
    "archive": Counter(row[2] for row in actual[150:]),
    "controls": Counter(row[2] for row in actual[:150]),
    "matches": len(actual),
    "expected_sha256": sha256(original.read_bytes()).hexdigest(),
    "actual_sha256": sha256((json.dumps(actual) + "\n").encode()).hexdigest(),
}
assert result["actual_sha256"] == result["expected_sha256"]
print(json.dumps(result, indent=2, sort_keys=True))
