"""Regrade saved responses in one offline container using the packed verifier."""

import argparse
import base64
import csv
import hashlib
import json
import re
import subprocess
import tomllib
import zipfile
from pathlib import Path

IMAGE = "python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
VERIFIER = {
    "Dockerfile": "57662c5721495aa4cbe7a03dbfa85986b9253df00dfde15d29408505ac57d847",
    "grade.py": "9aaec085b15a882ac2a165c9131b2e1ebb43598abee6459b5c94264eb44cf070",
    "test.sh": "7894d5833189aad6f461b49ea2fab60b5859d728303fc0636fc965437f919f27",
}
TASK = "lmb-2606-27066v1-alt1"
ROUNDS = ("round1", "round2", "round3")
SIDES = ("native", "harbor")

# Run the unmodified verifier in a fresh process for each exact byte sequence.
DRIVER = r"""
import base64, json, os, subprocess, sys
from pathlib import Path

answer = Path("/logs/artifacts/answer.txt")
answer.parent.mkdir(parents=True)
reward = Path("/logs/verifier/reward.txt")
for key, data in json.load(sys.stdin):
    reward.unlink(missing_ok=True)
    answer.write_bytes(base64.b64decode(data, validate=True))
    env = {"PATH": os.environ["PATH"]}
    if key is not None:
        env["GOLD_LETTER"] = key
    result = subprocess.run(["sh", "/tests/test.sh"], env=env, capture_output=True, timeout=10)
    if key in (None, "Z"):
        if result.returncode != 1 or reward.exists() or b"invalid verifier answer" not in result.stderr:
            raise RuntimeError("Expected rejection of missing or invalid key")
        print("rejected")
    else:
        result.check_returncode()
        print({b"0\n": 0, b"1\n": 1}[reward.read_bytes()])
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_tasks(root, manifest):
    require(manifest["tests"] == VERIFIER and len(manifest["tasks"]) == 116, "manifest")
    tasks = {}
    for slug, meta in sorted(manifest["tasks"].items()):
        require(re.fullmatch(r"lmb-\d{4}-\d{5}v\d+-(?:alt\d+|orig)", slug), slug)
        folder = root / slug
        files = {
            f.relative_to(folder).as_posix(): sha(f.read_bytes())
            for f in sorted(folder.rglob("*"))
            if f.is_file()
        }
        # Harbor 0.28 Packager.compute_content_hash on these seven regular files.
        digest = sha("".join(f"{k}\0{v}\n" for k, v in sorted(files.items())).encode())
        require(len(files) == meta["files"] == 7 and digest == meta["digest"], slug)
        require(
            {k[6:]: v for k, v in files.items() if k.startswith("tests/")} == VERIFIER,
            slug,
        )
        task = tomllib.loads((folder / "task.toml").read_text())
        require(task["task"]["name"] == f"livemathematicianbench/{slug}", slug)
        verifier = task["verifier"]
        require(verifier["environment_mode"] == "separate", slug)
        key = verifier["env"]["GOLD_LETTER"]
        require(re.fullmatch("[A-E]", key), slug)
        tasks[slug] = (task["metadata"]["source_id"], key)
    return tasks


def replay(tasks, proof, codex, tests):
    inputs = []
    records = []
    expected = []
    hashes = {}

    def add(slug, source, data, digest, score):
        require(sha(data) == digest and score in (0, 1), f"{source}/{slug}")
        inputs.append((tasks[slug][1], data))
        records.append([source, slug, digest, int(score)])
        expected.append(str(int(score)))

    table = proof / "measurements.csv"
    hashes[table.name] = sha(table.read_bytes())
    with table.open(newline="") as file:
        rows = list(csv.DictReader(file))
    index = {(r["round"], r["side"], r["task"]): r for r in rows}
    require(
        len(index) == len(rows) == len({r["generation_sha256"] for r in rows}) == 696,
        "coverage",
    )
    for phase in ROUNDS:
        archive = proof / "harbor_parity" / phase / "final-answers.zip"
        hashes[str(archive.relative_to(proof))] = sha(archive.read_bytes())
        with zipfile.ZipFile(archive) as answers:
            require(len(answers.namelist()) == 232, phase)
            for side in SIDES:
                for slug, (uid, _) in tasks.items():
                    row = index[phase, side, f"livemathematicianbench/{slug}"]
                    data = answers.read(
                        f"{side}/{slug.removeprefix('lmb-')}.answer.txt"
                    )
                    require(row["id"] == uid, uid)
                    require(
                        re.findall(rb"\\boxed\{([A-E])\}", data)
                        == [row["parsed"].encode()],
                        uid,
                    )
                    add(
                        slug,
                        f"{side}/{phase}",
                        data,
                        row["answer_sha256"],
                        int(row["score"]),
                    )

    trials = sorted((codex / "trials").glob("*.json"))
    require(len(trials) == 5 and TASK in {p.stem for p in trials}, "Codex records")
    for trial in trials:
        hashes["codex/trials/" + trial.name] = sha(trial.read_bytes())
        row = json.loads(trial.read_bytes())
        require(row["task_name"] == f"livemathematicianbench/{trial.stem}", trial.stem)
        require(row["reward_valid"] and row["exception_info"] is None, trial.stem)
        data = row["answer"].encode("utf-8")
        if trial.stem == TASK:
            require(data == b"\x08oxed{C}" and tasks[TASK][1] == "A", "Codex control")
        score = row["verifier_result"]["rewards"]["reward"]
        require(row["reward_txt"] == f"{int(score)}\n", trial.stem)
        add(trial.stem, "codex", data, row["answer_sha256"], score)

    controls = [
        ("literal_boxed_A", "A", rb"\boxed{A}", "1"),
        ("backspace_oxed_A", "A", b"\x08oxed{A}", "0"),
        ("plain_A", "A", b"A", "1"),
        ("wrong_key", "B", rb"\boxed{A}", "0"),
        ("missing_key", None, rb"\boxed{A}", "rejected"),
        ("invalid_key", "Z", rb"\boxed{A}", "rejected"),
    ]
    for _, key, data, result in controls:
        inputs.append((key, data))
        expected.append(result)
    payload = json.dumps([(k, base64.b64encode(d).decode()) for k, d in inputs])
    command = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/logs:rw,noexec,nosuid,size=16m",
        "--mount",
        f"type=bind,source={tests.resolve()},target=/tests,readonly",
        "-i",
        IMAGE,
        "python",
        "-I",
        "-S",
        "-c",
        DRIVER,
    ]
    result = subprocess.run(
        command, input=payload, text=True, stdout=subprocess.PIPE, check=True
    )
    actual = result.stdout.splitlines()
    for i, (got, want) in enumerate(zip(actual, expected, strict=True)):
        require(
            got == want, f"Replay mismatch at index {i}, got {got}, expected {want}"
        )
    results = [row + [int(got)] for row, got in zip(records, actual[:701], strict=True)]
    totals = {}
    for source, _, _, _, score in results:
        group = totals.setdefault(source, {"count": 0, "correct": 0})
        group["count"] += 1
        group["correct"] += score
    summary = {
        "image": IMAGE,
        "input_sha256": hashes,
        "verifier_sha256": VERIFIER,
        "tasks": len(tasks),
        "matched_saved_rewards": len(results),
        "scores": totals,
        "controls": {
            case[0]: got for case, got in zip(controls, actual[701:], strict=True)
        },
    }
    return summary, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tasks", "manifest", "parity", "codex", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_bytes())
    tasks = verify_tasks(args.tasks, manifest)
    summary, results = replay(
        tasks, args.parity, args.codex, args.tasks / TASK / "tests"
    )
    summary["manifest_sha256"] = sha(args.manifest.read_bytes())
    args.output.mkdir(parents=True, exist_ok=True)
    report = args.output / "replay.csv"
    with report.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            ["source", "task", "answer_sha256", "saved_reward", "replayed_reward"]
        )
        writer.writerows(results)
    summary["replay_csv_sha256"] = sha(report.read_bytes())
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["scores"], indent=2))


if __name__ == "__main__":
    main()
