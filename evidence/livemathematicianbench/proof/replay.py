"""Offline transport control. The fixture contains historical prediction letters only."""

import json
from pathlib import Path

from livemathematicianbench.agent import SingleTurnAgent
from livemathematicianbench.single_turn import request_hash


class ReplayAgent(SingleTurnAgent):
    @staticmethod
    def name() -> str:
        return "offline-letter-replay"

    def complete(self, request: dict) -> tuple[str, dict]:
        fixtures = json.loads(Path("offline-responses.json").read_text())
        return fixtures[request_hash(request)], {"offline": True}
