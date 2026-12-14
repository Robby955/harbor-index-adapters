"""Single-turn bridge loaded by the external Harbor runtime."""

import asyncio
import hashlib

from harbor.agents.base import BaseAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

from .single_turn import make_client, request_for, request_hash


class SingleTurnAgent(BaseAgent):
    @staticmethod
    def name() -> str:
        return "lmb-single-turn"

    def version(self) -> str:
        return "0.1.0"

    async def setup(self, environment: BaseEnvironment) -> None:
        # No software, tools or credentials are installed in the agent container.
        pass

    def complete(self, request: dict) -> tuple[str, dict]:
        with make_client() as client:
            response = client.chat.completions.create(**request)
        choice = response.choices[0]
        if choice.message.content is None:
            raise RuntimeError("Missing message content from provider")
        usage = response.usage
        return choice.message.content, {
            "served_model": response.model,
            "finish_reason": choice.finish_reason,
            "input_tokens": usage.prompt_tokens if usage else None,
            "output_tokens": usage.completion_tokens if usage else None,
        }

    async def run(
        self, instruction: str, environment: BaseEnvironment, context: AgentContext
    ) -> None:
        request = request_for(instruction, self.model_name or "")
        answer, metadata = await asyncio.to_thread(self.complete, request)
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
