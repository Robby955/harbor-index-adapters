"""Check revised grader against saved CMT outcomes without making model requests."""

import json
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

if not __debug__ or len(sys.argv) != 3:
    raise SystemExit("Usage: python -IB replay.py datasets/cmt-benchmark evidence.zip")
tasks = Path(sys.argv[1])
data = Path(sys.argv[2])
sha = lambda b: sha256(b).hexdigest()
assert (
    sha(data.read_bytes())
    == "1e5f9d48aa955bde54a2f554ccc7bc2e589728959791193458b08ce13ddd1679"
)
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
    "--env",
    "OPENBLAS_NUM_THREADS=1",
    "--env",
    "OMP_NUM_THREADS=1",
]
image = "cmt-audit:revised-v210"
names = {
    "/opt/cmt/worker.py": "worker.py",
    "/opt/cmt/grade.py": "grade.py",
    "/tests/test.sh": "test.sh",
    "/opt/cmt/evaluate.py": "upstream/evaluate.py",
    "/opt/cmt/cmtbench/__init__.py": "verifier_init.py",
}
for f in ["parser.py", "parser_rules.py", "evaluator.py"]:
    names["/opt/cmt/cmtbench/" + f] = "upstream/cmtbench/" + f
image_files = subprocess.check_output(
    cmd + [image, "sha256sum", *names], text=True, timeout=30
)
digests = {
    names[path]: digest for digest, path in map(str.split, image_files.splitlines())
}
assert len(digests) == len(names)
refs = {}
for i in range(50):
    test = tasks / f"cmt-{i:03d}/tests"
    for name, h in digests.items():
        assert sha((test / name).read_bytes()) == h, (i, name)
    ref = json.loads((test / "reference.json").read_bytes())
    assert ref["index"] == i
    refs[i] = ref

controller = r"""
import json,subprocess,sys
from pathlib import Path
p=Path('/logs/artifacts/answer.txt')
p.parent.mkdir()
file=Path('/tests/reference.json')
script=Path('/tests/test.sh')
body,cases=json.load(sys.stdin)
script.write_text(body)
for key,ref,answer in cases:
    file.write_text(json.dumps(ref))
    if answer is None:
        p.unlink(missing_ok=True)
    else:
        p.write_text(answer)
    subprocess.run(['sh',str(script)],check=True,timeout=70)
    r=json.loads(Path('/logs/verifier/grade.json').read_bytes())
    reward=int(Path('/logs/verifier/reward.txt').read_text())
    assert r['index']==ref['index'] and reward==r['reward']==int(r['status']=='correct')
    print(json.dumps([key,r['status'],reward]),flush=True)
"""

cases = []
expected = {}
with ZipFile(data) as z:
    for file in sorted(z.namelist()):
        if not file.endswith(".grade.json"):
            continue
        stem = file.removesuffix(".grade.json")
        grade = json.loads(z.read(file))
        other = json.loads(z.read(stem + ".cross.json"))
        record = json.loads(z.read(stem + ".json"))
        payload = z.read(stem + ".txt")
        assert (
            sha(payload)
            == grade["answer_sha256"]
            == other["answer_sha256"]
            == record["answer_sha256"]
        )
        assert grade["status"] == other["status"] and grade["reward"] == other["reward"]
        assert grade["index"] == record["index"] == other["index"]
        assert (
            stem == f"runs/{record['phase']}/{record['side']}/cmt-{record['index']:03d}"
        )
        if not payload:
            assert record["no_final_answer"] and grade["status"] == "missing"
        cases.append(
            (stem, refs[grade["index"]], payload.decode() if payload else None)
        )
        expected[stem] = [grade["status"], grade["reward"]]
assert len(cases) == len(expected) == 310
for name, answer, status in [
    ("reference", refs[33]["solution"], "correct"),
    ("tuple", r"\boxed{(a,c)}", "ungraded"),
]:
    key = f"control/033/{name}"
    cases.append((key, refs[33], answer))
    expected[key] = [status, int(status == "correct")]
args = cmd + [
    "--cap-add=SETUID",
    "--cap-add=SETGID",
    "--tmpfs=/logs:rw,mode=0755",
    "--tmpfs=/tests:rw,mode=0755",
    image,
    "python",
    "-IB",
    "-c",
    controller,
]
with subprocess.Popen(
    args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
) as proc:
    json.dump([(test / "test.sh").read_text(), cases], proc.stdin)
    proc.stdin.close()
    output = {}
    for raw in proc.stdout:
        key, status, reward = json.loads(raw)
        assert key not in output
        output[key] = [status, reward]
        assert output[key] == expected[key], (key, output[key], expected[key])
        if len(output) % 25 == 0:
            print(len(output), "checked", file=sys.stderr)
    assert proc.wait(timeout=10) == 0
assert output == expected
stats = {}
for k, v in output.items():
    phase = "/".join(k.split("/")[:-1])
    stats.setdefault(phase, Counter())[v[0]] += 1
print(
    json.dumps(
        {
            "verified": len(output) - 2,
            "submitted": sum(1 for _, _, answer in cases[:-2] if answer is not None),
            "digests": digests,
            "counts": stats,
            "grades": output,
        },
        indent=2,
        sort_keys=True,
    )
)
