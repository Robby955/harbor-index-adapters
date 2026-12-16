"""Run three review controls and their references against the submitted CMT snapshot offline."""

import json
import subprocess
import sys
from hashlib import sha1, sha256
from pathlib import Path
from zipfile import ZipFile

# The submitted reproduction directory supplies the exact source and two images.
if not __debug__ or len(sys.argv) != 3:
    raise SystemExit("Usage: python -IB reproduce.py reproduction evidence.zip")

ROOT = Path(sys.argv[1]).resolve()
TASKS = ROOT / "datasets/cmt-benchmark"
DATA = Path(sys.argv[2]).resolve()
DOCKER = [
    "docker",
    "run",
    "-i",
    "--rm",
    "--pull=never",
    "--network=none",
    "--read-only",
    "--security-opt=no-new-privileges",
    "--pids-limit=64",
    "--cpus=1",
    "--memory=1g",
    "-e",
    "OPENBLAS_NUM_THREADS=1",
    "-e",
    "OMP_NUM_THREADS=1",
]
ORIGINAL = r"""
import sys,json
sys.path.insert(0,'/probe')
from evaluate import evaluate_response
out=[]
for ref,answer in json.load(sys.stdin):
    row=dict(prompt_idx=ref['index'],model_name='control',parameters=ref['parameters'],function=ref['functions'],solution=ref['solution'],type=ref['type'],response=answer)
    r=evaluate_response(row)
    if r['success']:
        out.append('correct' if r['is_equivalent'] else 'incorrect')
    elif r['error'].startswith('Failed to parse model response'):
        out.append('ungraded')
    else:
        out.append(r['error'].partition(':')[0])
print(json.dumps(out))
"""
HARBOR = r"""
import sys,json,subprocess
from pathlib import Path
p=Path('/logs/artifacts/answer.txt')
p.parent.mkdir()
out=[]
for answer in json.load(sys.stdin):
    p.write_text(answer)
    r=subprocess.run(['sh','/tests/test.sh'],capture_output=True,timeout=45)
    reward=Path('/logs/verifier/reward.txt')
    grade=Path('/logs/verifier/grade.json')
    if r.returncode:
        assert b'RuntimeError: CMT reference or evaluator failed' in r.stderr, r.stderr
        assert not reward.exists() and not grade.exists()
        out.append('worker error, no reward')
    else:
        rec=json.loads(grade.read_bytes())
        assert rec['reward']==int(reward.read_text())==int(rec['status']=='correct')
        out.append(rec['status'])
print(json.dumps(out))
"""


def run(cmd, inputs):
    raw = subprocess.check_output(
        DOCKER + cmd, input=json.dumps(inputs).encode(), timeout=150
    )
    return json.loads(raw.splitlines()[-1])


def checks():
    assert (
        sha256(DATA.read_bytes()).hexdigest()
        == "1e5f9d48aa955bde54a2f554ccc7bc2e589728959791193458b08ce13ddd1679"
    )
    assert (
        sha256((ROOT / "cmt-sources.json").read_bytes()).hexdigest()
        == "cef0fd7198540f7f9d50676c0a3c6163d882c8095bc1a798259f9210db665d28"
    )
    references = {k: TASKS / f"cmt-{k:03d}/tests/reference.json" for k in (1, 2, 33)}
    refs = {k: json.loads(path.read_bytes()) for k, path in references.items()}

    for item, expected in json.loads((ROOT / "cmt-sources.json").read_bytes())[
        "git_blob_sha1"
    ].items():
        b = (ROOT / "source" / item.split("/", 1)[1]).read_bytes()
        assert sha1(b"blob %d\0" % len(b) + b).hexdigest() == expected
    data = (ROOT / "source/cmt.jsonl").read_bytes()
    assert (
        sha256(data).hexdigest()
        == json.loads((ROOT / "cmt-sources.json").read_bytes())["dataset_sha256"]
    )
    rows = list(map(json.loads, data.splitlines()))
    assert [row["index"] for row in rows] == list(range(50))
    for index, ref in refs.items():
        assert all(rows[index][key] == v for key, v in ref.items())
    worker_files = {
        "worker.py": "590639fac3d1c1478cc42e81a3c1fa631fa5dd99fb8ede72f609e65e87416a14",
        "grade.py": "dd40ca5b33ef1129c8ff0211ba2ea35d969a0f5e890232c5c507c93f0ae87c70",
        "test.sh": "47a07c917df102525c31e72b1d908054ef279993081397c0f42f7d40ee992f6a",
    }
    paths = {
        "/opt/cmt/worker.py": worker_files["worker.py"],
        "/opt/cmt/grade.py": worker_files["grade.py"],
        "/tests/test.sh": worker_files["test.sh"],
    }
    for name in (
        "evaluate.py",
        "cmtbench/evaluator.py",
        "cmtbench/parser.py",
        "cmtbench/parser_rules.py",
    ):
        paths["/opt/cmt/" + name] = sha256(
            (ROOT / "source" / name).read_bytes()
        ).hexdigest()
    hashes = subprocess.check_output(
        DOCKER
        + [
            "--cap-drop=ALL",
            "--user=65534:65534",
            "cmt-crosscheck:v210",
            "sha256sum",
            *paths,
        ],
        text=True,
        timeout=30,
    )
    assert {line.split()[1]: line.split()[0] for line in hashes.splitlines()} == paths
    # Only the two reported tasks have these multiple-answer reference forms.
    multi = [r for r in rows if ";" in r["solution"]]
    functional = [
        r["index"] for r in multi if r["functions"] or "NC" in r["parameters"]
    ]
    coordinate = [
        r["index"] for r in multi if "(" in r["solution"] and "," in r["solution"]
    ]
    assert functional == [1] and coordinate == [2]
    model = refs[1]["solution"].split(";")[0]
    corners = refs[2]["solution"][8:-2].split("; ")
    assert len(corners) == 6
    cases = {
        1: model + "; " + model[8:] + "}$",
        2: r"$\boxed{" + "; ".join(reversed(corners)) + "}$",
        33: r"\boxed{(a,c)}",
    }
    for k, ref in refs.items():
        inputs = {"reference": ref["solution"], "review": cases[k]}
        historical = {}
        with ZipFile(DATA) as z:
            for phase in ("round1", "round2", "round3", "sanity"):
                for side in ("native", "harbor"):
                    prefix = f"runs/{phase}/{side}/cmt-{k:03d}"
                    if phase == "sanity" and k != 1:
                        continue
                    answer = z.read(prefix + ".txt")
                    g = json.loads(z.read(prefix + ".grade.json"))
                    assert sha256(answer).hexdigest() == g["answer_sha256"]
                    key = phase + "/" + side
                    inputs[key] = answer.decode()
                    historical[key] = g["status"]
        if k == 2:
            for name in historical:
                inputs["spacing/" + name] = inputs[name].replace(r"\ ", " ")
                inputs["plain/" + name] = (
                    inputs["spacing/" + name]
                    .replace(r"\left", "")
                    .replace(r"\right", "")
                )
        upstream = run(
            [
                "--cap-drop=ALL",
                "--user=65534:65534",
                "-v",
                str(ROOT / "source") + ":/probe:ro",
                "--workdir=/probe",
                "cmt-check-only:py312-c1141831",
                "python",
                "-IB",
                "-c",
                ORIGINAL,
            ],
            [(ref, v) for v in inputs.values()],
        )
        harbor = run(
            [
                "--cap-drop=ALL",
                "--cap-add=SETUID",
                "--cap-add=SETGID",
                "--tmpfs=/logs:rw,mode=0755",
                "-v",
                str(references[k]) + ":/tests/reference.json:ro",
                "cmt-crosscheck:v210",
                "python",
                "-IB",
                "-c",
                HARBOR,
            ],
            list(inputs.values()),
        )
        for name, n, h in zip(inputs, upstream, harbor, strict=True):
            if name == "review":
                assert (n, h) == {
                    1: ("correct", "correct"),
                    2: ("incorrect", "incorrect"),
                    33: ("Error expanding expressions", "worker error, no reward"),
                }[k]
            else:
                assert n == h, (k, name, n, h)
            if name in historical:
                assert n == h == historical[name], (k, name, n, h)
            if name.startswith("plain/"):
                assert n == h == "correct"
            if name.startswith("spacing/"):
                expected = "ungraded" if name == "spacing/round1/native" else "correct"
                assert n == h == expected
            if name == "reference":
                assert n == h == "correct"
        print(
            json.dumps(
                {
                    "index": k,
                    "reference": inputs["reference"],
                    "example": cases[k],
                    "native": upstream[1],
                    "harbor": harbor[1],
                    "saved": historical,
                    "format_checks": {
                        name: upstream[i]
                        for i, name in enumerate(inputs)
                        if name.startswith(("spacing/", "plain/"))
                    },
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    checks()
