"""Single-turn bridge loaded by the external Harbor runtime."""

import asyncio
import hashlib

from harbor.agents.base import BaseAgent
from harbor.agents.installed.base import AgentAuthenticationError, ModelNotFoundError
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

from .single_turn import (
    ConfigurationError,
    completion_options,
    make_client,
    request_for,
    request_hash,
)


class SingleTurnAgent(BaseAgent):
    def __init__(self, *args, profile: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.profile = profile

    @staticmethod
    def name() -> str:
        return "lmb-single-turn"

    def version(self) -> str:
        return "0.2.0"

    async def setup(self, environment: BaseEnvironment) -> None:
        # No software, tools or credentials are installed in the agent container.
        pass

    def complete(self, request: dict) -> tuple[str, dict]:
        options = completion_options(self.profile)
        client = make_client(self.profile) if self.profile else make_client()
        with client:
            response = client.chat.completions.create(**request, **options)
        choice = response.choices[0]
        if choice.message.content is None:
            raise RuntimeError("Missing message content from provider")
        usage = response.usage
        extra_body = options.pop("extra_body", {})
        return choice.message.content, {
            "profile": self.profile,
            "wire_sha256": request_hash({**request, **options, **extra_body}),
            "served_model": response.model,
            "finish_reason": choice.finish_reason,
            "input_tokens": usage.prompt_tokens if usage else None,
            "output_tokens": usage.completion_tokens if usage else None,
        }

    async def run(
        self, instruction: str, environment: BaseEnvironment, context: AgentContext
    ) -> None:
        if not self.model_name or not self.model_name.strip():
            raise ModelNotFoundError("Specify the model with -m")
        try:
            request = request_for(instruction, self.model_name)
            answer, metadata = await asyncio.to_thread(self.complete, request)
        except ConfigurationError as exc:
            # Harbor excludes this pre-inference failure from grading and metrics.
            raise AgentAuthenticationError(str(exc)) from exc
        context.n_input_tokens = metadata.get("input_tokens")
        context.n_output_tokens = metadata.get("output_tokens")
        context.metadata = {
            **metadata,
            "request_sha256": request_hash(request),
            "answer_sha256": hashlib.sha256(answer.encode()).hexdigest(),
        }
        response = self.logs_dir / "answer.txt"
        response.write_text(answer, encoding="utf-8")
        await environment.upload_file(response, "/logs/artifacts/answer.txt")
