"""Check configuration offline, including Harbor's treatment of invalid trials."""

import asyncio
import json
import os
import unittest
from functools import partial
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from livemathematicianbench.single_turn import (
    OPENROUTER_URL,
    PARITY_PROFILE,
    SUFFIX,
    ConfigurationError,
    completion_options,
    make_client,
    request_for,
    request_hash,
)


class RequestSettings(unittest.TestCase):
    def test_single_turn_requires_the_original_instruction(self):
        for instruction in ("Question", "Question" + SUFFIX + "\n\nExtra guidance"):
            with (
                self.subTest(instruction=instruction),
                self.assertRaises(ConfigurationError),
            ):
                request_for(instruction, "model")

    def test_profile_is_explicit(self):
        self.assertEqual(completion_options(None), {})
        with self.assertRaises(ConfigurationError):
            completion_options("unknown")

    @unittest.skipUnless(find_spec("openai"), "Needs the OpenAI SDK")
    def test_validate_connection_before_sending(self):
        for base in (
            "",
            "http://localhost/",
            "https://user:pass@host",
            "https://[broken",
            "https://bad host",
            "https://host:99999",
            "https://host/?key=private",
            "https://host/#fragment",
        ):
            with (
                self.subTest(base=base),
                patch.dict(os.environ, LMB_API_KEY="local", LMB_BASE_URL=base),
                self.assertRaises(ConfigurationError),
            ):
                make_client()
        with (
            patch.dict(
                os.environ, LMB_API_KEY="local", LMB_BASE_URL="https://other.invalid"
            ),
            self.assertRaises(ConfigurationError),
        ):
            make_client(PARITY_PROFILE)


HAS_RUNTIME = find_spec("harbor") is not None and find_spec("openai") is not None
if HAS_RUNTIME:
    with patch.dict(os.environ, LITELLM_LOCAL_MODEL_COST_MAP="True"):
        from livemathematicianbench.agent import SingleTurnAgent


@unittest.skipUnless(HAS_RUNTIME, "Needs the Harbor evaluation runtime")
class AgentTests(unittest.TestCase):
    def test_extra_instructions_stop_before_inference_and_grading(self):
        from harbor.agents.installed.base import AgentAuthenticationError
        from harbor.models.trial.error_policy import policy_for

        agent = SingleTurnAgent(logs_dir=Path("."), model_name="model")
        instruction = "Question" + SUFFIX + "\n\nUse the write_file tool."
        with patch.object(agent, "complete") as complete:
            with self.assertRaisesRegex(
                AgentAuthenticationError, "extra_instructions"
            ) as caught:
                asyncio.run(agent.run(instruction, None, None))
            complete.assert_not_called()
        self.assertIsInstance(caught.exception.__cause__, ConfigurationError)
        policy = policy_for(type(caught.exception).__name__)
        self.assertFalse(policy.should_retry)
        self.assertFalse(policy.should_grade)
        self.assertFalse(policy.has_valid_reward)

    def test_invalid_configuration_is_never_graded(self):
        from harbor.agents.installed.base import (
            AgentAuthenticationError,
            ModelNotFoundError,
        )
        from harbor.models.trial.error_policy import policy_for

        for model, key, url, error in [
            (None, "local", OPENROUTER_URL, ModelNotFoundError),
            ("model", "", OPENROUTER_URL, AgentAuthenticationError),
            ("model", " ", OPENROUTER_URL, AgentAuthenticationError),
            ("model", "local", "", AgentAuthenticationError),
            ("model", "local", "http://invalid", AgentAuthenticationError),
        ]:
            with (
                self.subTest(model=model, url=url),
                patch.dict(os.environ, LMB_API_KEY=key, LMB_BASE_URL=url),
            ):
                agent = SingleTurnAgent(logs_dir=Path("."), model_name=model)
                with self.assertRaises(error) as caught:
                    asyncio.run(agent.run("Test" + SUFFIX, None, None))
                policy = policy_for(type(caught.exception).__name__)
                self.assertFalse(policy.should_retry)
                self.assertFalse(policy.should_grade)
                self.assertFalse(policy.has_valid_reward)

    def test_sdk_sends_original_request_and_optional_profile(self):
        import httpx
        from openai import OpenAI

        request = request_for("Question" + SUFFIX, "local")
        routing = {
            "max_tokens": 65536,
            "provider": {
                "only": ["deepinfra/fp8"],
                "allow_fallbacks": False,
                "require_parameters": True,
                "max_price": {"prompt": 0.2, "completion": 0.6},
            },
        }
        for profile, extra in [(None, {}), (PARITY_PROFILE, routing)]:

            def respond(req, extra=extra):
                self.assertEqual(str(req.url), OPENROUTER_URL + "/chat/completions")
                self.assertEqual(json.loads(req.content), {**request, **extra})
                return httpx.Response(
                    200,
                    request=req,
                    json={
                        "id": "local",
                        "object": "chat.completion",
                        "created": 0,
                        "model": "local",
                        "choices": [
                            {
                                "index": 0,
                                "finish_reason": "stop",
                                "message": {"role": "assistant", "content": "B"},
                            }
                        ],
                    },
                )

            with (
                self.subTest(profile=profile),
                patch.dict(
                    os.environ, LMB_API_KEY="local", LMB_BASE_URL=OPENROUTER_URL
                ),
                httpx.Client(
                    transport=httpx.MockTransport(respond), trust_env=False
                ) as client,
                patch("openai.OpenAI", partial(OpenAI, http_client=client)),
                patch(
                    "socket.getaddrinfo", side_effect=AssertionError("Unexpected DNS")
                ),
                patch(
                    "socket.socket.connect",
                    side_effect=AssertionError("Unexpected network"),
                ),
            ):
                agent = SingleTurnAgent(
                    logs_dir=Path("."), model_name="local", profile=profile
                )
                answer, metadata = agent.complete(request)
                self.assertEqual(answer, "B")
                self.assertEqual(
                    metadata["wire_sha256"], request_hash({**request, **extra})
                )
                self.assertEqual(metadata["profile"], profile)
