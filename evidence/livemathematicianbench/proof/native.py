"""Run the pinned evaluator with a supplied OpenAI-compatible client, without Azure setup."""

import ast
import hashlib
import json
import random
import re
import time
from pathlib import Path
from types import SimpleNamespace
from livemathematicianbench.single_turn import EFFORT, make_client, request_hash

REVISION = "524d8fdc5a987c9d43948ccdbd7d76ba03fbd970"
SCRIPT_SHA = "312ff8fec6154a4e9a5679f253ffded0b593d9b2e7dcd527be2da384c11b8690"
DATA_SHA = "e660817bcd71fd2c1580f24c3d9f708f35d1ec11431d4defa827a94433cc082e"


def checked(path: Path, sha: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"Unexpected bytes for {path}")
    return data


def original(directory: Path) -> dict:
    """Load only the original evaluation functions, verified before compilation."""
    path = directory / "test_qa_accuracy.py"
    tree = ast.parse(checked(path, SCRIPT_SHA))
    names = {
        "extract_answer",
        "format_mcq_prompt",
        "shuffle_choices",
        "get_model_answer",
        "evaluate_entry",
        "is_retryable_error",
        "is_timeout_error",
    }
    functions = [
        f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in names
    ]
    if {f.name for f in functions} != names:
        raise ValueError("Incomplete native evaluator")
    scope = {"re": re, "random": random, "time": time}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), scope)
    return scope


def evaluate(scope, record, client, model):
    settings = SimpleNamespace(
        seed=20260227,
        reasoning_effort=EFFORT,
        fallback_reasoning_effort=None,
        fallback_trigger="timeout",
        model_id=model,
        max_retries=1,
        retry_sleep_seconds=0,
    )
    attempt = scope["evaluate_entry"](
        {**record, "_theorem_type": "ge5_hard"},
        1,
        1,
        settings,
        [("configured", client)],
    )
    if attempt.get("skipped") or attempt["result_item"]["error"]:
        raise RuntimeError(f"Native evaluator did not score {record['id']}")
    return attempt["result_item"]


class Recorder:
    def __init__(self, client):
        self.client = client
        self.chat = SimpleNamespace(completions=self)
        self.details = {}

    def create(self, **request):
        response = self.client.chat.completions.create(**request)
        choice = response.choices[0]
        if choice.message.content is None:
            raise RuntimeError("Missing message content from provider")
        self.details = dict(
            request_sha256=request_hash(request),
            served_model=response.model,
            finish_reason=choice.finish_reason,
            answer_sha256=hashlib.sha256(choice.message.content.encode()).hexdigest(),
            input_tokens=response.usage.prompt_tokens if response.usage else None,
            output_tokens=response.usage.completion_tokens if response.usage else None,
        )
        return response


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--split", choices=["sanity", "parity"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--execute-approved-plan", action="store_true", required=True)
    args = parser.parse_args()
    scope = original(args.data)
    rows = json.loads(checked(args.data / "hard-202606.json", DATA_SHA))
    index = {r["id"]: r for r in rows}
    ids = json.loads(args.selection.read_text())[args.split]
    if (
        len(ids) != (5 if args.split == "sanity" else 8)
        or len(set(ids)) != len(ids)
        or set(ids) - index.keys()
    ):
        parser.error("Unexpected selection")
    with args.output.open("x", encoding="utf-8") as out, make_client() as client:
        for uid in ids:
            recorder = Recorder(client)
            row = evaluate(scope, index[uid], recorder, args.model)
            out.write(
                json.dumps(
                    dict(
                        id=uid,
                        model=args.model,
                        score=int(row["is_correct"]),
                        parsed=row["model_answer"],
                        **recorder.details,
                    )
                )
                + "\n"
            )
            out.flush()


if __name__ == "__main__":
    main()
