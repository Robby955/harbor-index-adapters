"""Exercise both real SDK request paths on an in-memory transport. No network calls."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from openai import OpenAI

from compare import compare
from livemathematicianbench.agent import SingleTurnAgent
from livemathematicianbench.single_turn import request_for
from native import Recorder, evaluate, original, checked, DATA_SHA


class Tests(unittest.TestCase):
    def test_native_and_harbor_sdk_payloads(self):
        data = Path("lm")
        scope = original(data)
        record = json.loads(checked(data / "hard-202606.json", DATA_SHA))[0]
        path = Path(
            "datasets/livemathematicianbench/lmb-2606-27329v2-alt1/instruction.md"
        )
        payloads = []

        def respond(req):
            payloads.append(json.loads(req.content))
            return httpx.Response(
                200,
                json={
                    "id": "local",
                    "object": "chat.completion",
                    "created": 0,
                    "model": "offline",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": r"\boxed{D}"},
                        }
                    ],
                },
            )

        def create_client():
            return OpenAI(
                api_key="local-transport-only",
                base_url="https://offline.invalid/v1",
                max_retries=0,
                http_client=httpx.Client(transport=httpx.MockTransport(respond)),
            )

        with create_client() as client:
            result = evaluate(scope, record, Recorder(client), "offline")
        self.assertEqual(result["model_answer"], "D")
        with patch(
            "livemathematicianbench.agent.make_client", side_effect=create_client
        ):
            answer, meta = SingleTurnAgent(
                logs_dir=Path("."), model_name="offline"
            ).complete(request_for(path.read_text(), "offline"))
        self.assertEqual(answer, r"\boxed{D}")
        self.assertEqual(meta["served_model"], "offline")
        self.assertEqual(len(payloads), 2)
        self.assertEqual(payloads[0], payloads[1])
        self.assertEqual(set(payloads[0]), {"model", "messages", "reasoning_effort"})

    def test_sample_sem_and_ranges(self):
        r = compare([0.25, 0.5, 0.75], [0.75, 1, 1])
        self.assertTrue(r["overlap"])
        self.assertAlmostEqual(r["original"]["sem"], 0.25 / 3**0.5)
        self.assertFalse(compare([0, 0, 0.5], [0.75, 0.75, 1])["overlap"])
        for a, b in [([1], [0]), ([1, 0], [1, 1, 1]), ([0, 0, 3], [0, 1, 1])]:
            with self.assertRaises(ValueError):
                compare(a, b)


if __name__ == "__main__":
    unittest.main()
