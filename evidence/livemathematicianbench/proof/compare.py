"""Validate complete paired attempt ledgers before reporting a three-run comparison."""

import argparse
import json
import math
import statistics
from pathlib import Path
import tomllib

from livemathematicianbench.single_turn import request_for, request_hash


def stats(scores: list[float]) -> dict:
    if len(scores) < 2 or any(not 0 <= s <= 1 for s in scores):
        raise ValueError("Need at least two valid runs")
    return dict(
        runs=scores,
        mean=statistics.mean(scores),
        sem=statistics.stdev(scores) / math.sqrt(len(scores)),
    )


def compare(a, b):
    if len(a) != len(b):
        raise ValueError("Mismatched run counts")
    return dict(
        original=stats(a),
        harbor=stats(b),
        overlap=max(a) >= min(b) and max(b) >= min(a),
        paired_mse=statistics.mean((x - y) ** 2 for x, y in zip(a, b, strict=True)),
    )


def read_pair(native, job, expected, model):
    summary = json.loads((job / "result.json").read_text())
    metrics = summary["stats"]
    if (
        not summary["finished_at"]
        or metrics["n_completed_trials"] != len(expected)
        or any(
            metrics[k] for k in ["n_errored_trials", "n_retries", "n_cancelled_trials"]
        )
    ):
        raise ValueError(f"Incomplete job or retries require manual audit: {job}")
    native_rows = [json.loads(line) for line in native.read_text().splitlines()]
    if len(native_rows) != len(expected) or {r["id"] for r in native_rows} != set(
        expected
    ):
        raise ValueError(f"Unexpected native ID set: {native}")
    by_id = {r["id"]: r for r in native_rows}
    differences = []
    scores = []
    served = set()
    seen = set()
    for file in job.glob("*/result.json"):
        trial = json.loads(file.read_text())
        if (
            trial["exception_info"]
            or trial["agent_info"]["name"] != "lmb-single-turn"
            or trial["agent_info"]["version"] != "0.1.0"
            or trial["config"]["job_id"] != summary["id"]
            or trial["verifier_environment_mode"] != "separate"
        ):
            raise ValueError(f"Invalid trial: {file}")
        uid = next((k for k, v in expected.items() if v[0] == trial["task_name"]), None)
        if uid is None or uid in seen:
            raise ValueError(f"Unknown or duplicate task: {file}")
        seen.add(uid)
        row = by_id[uid]
        metadata = trial["agent_result"]["metadata"]
        if (
            row["model"] != model
            or not row["served_model"]
            or row["served_model"] != metadata["served_model"]
            or row["request_sha256"] != metadata["request_sha256"]
            or row["request_sha256"] != expected[uid][1]
        ):
            raise ValueError(f"Different model or request for {uid}")
        served.add(row["served_model"])
        a = row["score"]
        b = trial["verifier_result"]["rewards"]["reward"]
        if (
            a not in (0, 1)
            or b not in (0, 1)
            or float((file.parent / "verifier/reward.txt").read_text()) != b
        ):
            raise ValueError(f"Invalid score for {uid}")
        scores.append((a, b))
        if a != b:
            differences.append(uid)
    if seen != set(expected) or len(served) != 1:
        raise ValueError("Incomplete or mixed-model pair")
    return dict(
        job_id=summary["id"],
        model=served.pop(),
        original=statistics.mean(s[0] for s in scores),
        harbor=statistics.mean(s[1] for s in scores),
        different_outcomes=sorted(differences),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument(
        "--pair",
        action="append",
        nargs=2,
        type=Path,
        required=True,
        metavar=("NATIVE_JSONL", "HARBOR_JOB"),
    )
    parser.add_argument("--split", choices=["sanity", "parity"], required=True)
    args = parser.parse_args()
    ids = json.loads(args.selection.read_text())[args.split]
    if len(set(ids)) != (5 if args.split == "sanity" else 8):
        parser.error("Unexpected task selection")
    expected = {}
    for p in args.dataset.glob("*/task.toml"):
        cfg = tomllib.loads(p.read_text())
        uid = cfg["metadata"]["source_id"]
        if uid in ids:
            request = request_for((p.parent / "instruction.md").read_text(), args.model)
            expected[uid] = (cfg["task"]["name"], request_hash(request))
    if set(expected) != set(ids):
        parser.error("Selected questions missing from dataset")
    n = len(args.pair)
    if (
        n not in ([1] if args.split == "sanity" else [1, 3])
        or len({a.resolve() for a, _ in args.pair}) != n
    ):
        parser.error("Provide a distinct native ledger per run")
    pairs = [read_pair(a, b, expected, args.model) for a, b in args.pair]
    if len({p["job_id"] for p in pairs}) != n or len({p["model"] for p in pairs}) != 1:
        parser.error("Repeated job or changed model")
    result = dict(split=args.split, pairs=pairs)
    if n == 3:
        result.update(
            compare([p["original"] for p in pairs], [p["harbor"] for p in pairs])
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
