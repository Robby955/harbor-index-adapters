"""Shared one-request configuration for Harbor and the native runner."""

import hashlib
import json
import os
from urllib.parse import urlsplit

SYSTEM = "You are an expert mathematician. Answer accurately."
SUFFIX = "\n\nWrite your response to /logs/artifacts/answer.txt."
EFFORT = "medium"
TIMEOUT = 600.0


def request_for(instruction: str, model_id: str) -> dict:
    text = instruction.removesuffix("\n")
    if not text.endswith(SUFFIX) or not model_id:
        raise ValueError("Expected a generated instruction and an explicit model ID")
    return {
        "model": model_id,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": text.removesuffix(SUFFIX)},
        ],
        "reasoning_effort": EFFORT,
    }


def request_hash(request: dict) -> str:
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()


def make_client():
    """Run only on the host. Never put API credentials into the task environment."""
    from openai import OpenAI

    base = os.environ.get("LMB_BASE_URL", "")
    url = urlsplit(base)
    key = os.environ.get("LMB_API_KEY")
    if (
        not key
        or url.scheme != "https"
        or not url.hostname
        or url.username
        or url.query
        or url.fragment
    ):
        raise ValueError("Set LMB_API_KEY and the approved HTTPS LMB_BASE_URL")
    return OpenAI(api_key=key, base_url=base, timeout=TIMEOUT, max_retries=0)
