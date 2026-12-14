"""Check Harbor receipts against generated tasks, pinned references and offline controls."""

import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from dirhash import dirhash
from harbor.publisher.packager import Packager

from native import checked
from check import EVAL_SHA, DATA, DATASET


def audit(name, agent, count):
    job = Path("jobs") / name
    report = json.loads((job / "result.json").read_text())
    stats = report["stats"]
    assert report["finished_at"]
    assert stats["n_completed_trials"] == report["n_total_trials"] == count
    assert (
        stats["n_errored_trials"]
        == stats["n_retries"]
        == stats["n_cancelled_trials"]
        == 0
    )
    results = list(job.glob("*/result.json"))
    assert len(results) == count
    reference = json.loads(checked(DATA / "june_eval.json", EVAL_SHA))[
        "detailed_results"
    ]
    labels = {r["id"]: r for r in reference}
    records = {
        r["task"]: r
        for r in json.loads(Path("offline-check.json").read_text())["tasks"]
    }
    selected = json.loads(Path("selection.json").read_text())
    expected_ids = {
        "oracle": set(labels),
        "nop": set(selected["parity"]),
        "offline-letter-replay": set(selected["sanity"]),
    }[agent]
    summary = []
    with ZipFile(name + ".zip", "w", compression=ZIP_DEFLATED) as archive:
        for filename in ["result.json", "config.json", "lock.json"]:
            archive.write(job / filename, filename)
        for file in sorted(results):
            trial = json.loads(file.read_text())
            assert trial["exception_info"] is None and trial["finished_at"]
            assert trial["agent_info"]["name"] == agent
            assert trial["config"]["job_id"] == report["id"]
            assert trial["config"]["environment"]["type"] == "docker"
            assert trial["verifier_environment_mode"] == "separate"
            task = trial["task_name"]
            rec = records[task]
            source = rec["id"]
            original = DATASET / task.split("/")[1]
            assert (
                dirhash(original, "sha256")
                == rec["task_checksum"]
                == trial["task_checksum"]
            )
            digest = "sha256:" + Packager.compute_content_hash(original)[0]
            assert (
                digest
                == json.loads((file.parent / "lock.json").read_text())["task"]["digest"]
            )
            expected = labels[source]
            answer = file.parent / "artifacts/logs/artifacts/answer.txt"
            if agent == "nop":
                assert not answer.exists()
                reward = 0
            elif agent == "oracle":
                assert (
                    answer.read_bytes()
                    == ("\\boxed{" + expected["correct_answer"] + "}\n").encode()
                )
                reward = 1
            else:
                assert expected["model_answer"] is not None
                assert (
                    answer.read_bytes()
                    == ("\\boxed{" + expected["model_answer"] + "}").encode()
                )
                assert (
                    trial["agent_result"]["metadata"]["request_sha256"]
                    == rec["request_sha256"]
                )
                reward = int(expected["is_correct"])
            assert int((file.parent / "verifier/reward.txt").read_text()) == reward
            assert trial["verifier_result"]["rewards"] == {"reward": float(reward)}
            summary.append(
                dict(id=source, trial=trial["trial_name"], reward=reward, digest=digest)
            )
            # Remove only the absolute local URI. All scores, statuses and timing are unchanged.
            trial.pop("trial_uri")
            archive.writestr(
                str(file.relative_to(job)), json.dumps(trial, indent=2) + "\n"
            )
            for relative in [
                "config.json",
                "lock.json",
                "verifier/reward.txt",
                "artifacts/manifest.json",
                "artifacts/logs/artifacts/answer.txt",
            ]:
                extra = file.parent / relative
                if extra.is_file():
                    archive.write(extra, str(extra.relative_to(job)))
        assert {r["id"] for r in summary} == expected_ids
    values = sum(r["reward"] for r in summary)
    assert (
        abs(next(iter(stats["evals"].values()))["metrics"][0]["mean"] - values / count)
        < 1e-10
    )
    Path(name + "-audit.json").write_text(
        json.dumps(
            {
                "job": name,
                "agent": agent,
                "trials": count,
                "errors": 0,
                "retries": 0,
                "reward_sum": values,
                "results": summary,
            },
            indent=2,
        )
        + "\n"
    )
    print(
        f"{name}: {count} checked, {values} reward 1, {count - values} reward 0, no errors or retries"
    )


if __name__ == "__main__":
    audit("june-oracle", "oracle", 116)
    audit("control-nop", "nop", 8)
    audit("control-replay", "offline-letter-replay", 5)
