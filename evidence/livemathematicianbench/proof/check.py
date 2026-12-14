"""Compare generated June tasks against pinned upstream functions and labels offline."""

import hashlib
import json
import re
import runpy
import tomllib
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from harbor.models.task.task import Task
from livemathematicianbench.adapter import questions
from livemathematicianbench.single_turn import request_for, request_hash
from native import DATA_SHA, checked, evaluate, original

EVAL_SHA = "13389c57f3f08cb7cc80269a34a9d250b605a1ff7458bcd6836399b042601a40"
DATA = Path("lm")
DATASET = Path("datasets/livemathematicianbench")
MODEL = "offline-letter-replay"


class Capture:
    def __init__(self, answer: str):
        self.answer = answer
        self.chat = SimpleNamespace(completions=self)
        self.requests = []

    def create(self, **request):
        self.requests.append(request)
        choice = SimpleNamespace(message=SimpleNamespace(content=self.answer))
        return SimpleNamespace(choices=[choice])


def main():
    scope = original(DATA)
    selection = {
        split: [q.source_id for q in questions(split, DATA)]
        for split in ["sanity", "parity"]
    }
    assert len(set(selection["sanity"] + selection["parity"])) == 13
    Path("selection.json").write_text(json.dumps(selection, indent=2) + "\n")
    rows = json.loads(checked(DATA / "hard-202606.json", DATA_SHA))
    published = json.loads(checked(DATA / "june_eval.json", EVAL_SHA))[
        "detailed_results"
    ]
    labels = {r["id"]: r for r in published}
    paths = {
        tomllib.loads(p.read_text())["metadata"]["source_id"]: p.parent
        for p in DATASET.glob("*/task.toml")
    }
    assert set(paths) == set(labels) == {r["id"] for r in rows}
    assert len(paths) == len(labels) == len(rows) == 116
    assert len(list(DATASET.glob("*/task.toml"))) == 116
    counts = Counter()
    receipts = []
    fixtures = {}
    for row in rows:
        uid = row["id"]
        task_dir = paths[uid]
        task = Task(task_dir)
        assert task.name == "livemathematicianbench/" + task_dir.name
        assert not re.search(
            r"livemathematician|arxiv|https?://|\\cite\{", task.instruction, re.I
        )
        assert uid not in task.instruction
        label = labels[uid]
        gold = label["correct_answer"]
        if label["error"]:
            # This row has a reference key but no historical response to replay.
            counts["upstream_missing"] += 1
            assert label["model_answer"] is None
        predicted = label["model_answer"]
        response = rf"\boxed{{{predicted}}}" if predicted else ""
        client = Capture(response)
        native = evaluate(scope, row, client, MODEL)
        request = request_for(task.instruction, MODEL)
        assert client.requests == [request]
        assert native["correct_answer"] == gold
        assert len(task.config.task.authors) == 8
        assert (
            (task_dir / "solution/solve.sh")
            .read_text()
            .endswith(f"'\\boxed{{{gold}}}' > /logs/artifacts/answer.txt\n")
        )
        assert (
            (task_dir / "tests/test.sh")
            .read_text()
            .endswith(f"answer.txt {gold} > /logs/verifier/reward.txt\n")
        )
        grader = runpy.run_path(str(task_dir / "tests/grade.py"))["extract_answer"]
        for letter in "ABCDE":
            assert (grader(rf"\boxed{{{letter}}}") == gold) == (letter == gold)
            counts["correct_accepted" if letter == gold else "wrong_rejected"] += 1
        assert grader("") is None
        counts["blank_rejected"] += 1
        for text in [
            response,
            r"\boxed{d}",
            r"Answer B. \boxed{e}",
            r"\boxed{A} \boxed{E}",
            "final answer is: (C)",
            "answer is b",
            "Answer:(d)",
            "boxED{d}",
            "E. ",
            "n/a",
            "boxed{C}",
            "Answer",
            "Answer is certainly B",
            "α\nb)",
        ]:
            assert grader(text) == scope["extract_answer"](text)
        digest = request_hash(request)
        if predicted:
            assert (
                (grader(response) == gold)
                == native["is_correct"]
                == label["is_correct"]
            )
            fixtures[digest] = response
            counts["published_letters_checked"] += 1
        counts["identical_requests"] += 1
        receipts.append(
            {
                "task": task.name,
                "id": uid,
                "prompt_sha256": hashlib.sha256(
                    request["messages"][1]["content"].encode()
                ).hexdigest(),
                "request_sha256": digest,
                "historical_letter_present": bool(predicted),
                "task_checksum": task.checksum,
            }
        )
    assert len(set(r["prompt_sha256"] for r in receipts)) == 116
    Path("offline-responses.json").write_text(json.dumps(fixtures))
    Path("offline-check.json").write_text(
        json.dumps(dict(counts=counts, tasks=receipts), indent=2) + "\n"
    )
    print(dict(counts))


if __name__ == "__main__":
    main()
