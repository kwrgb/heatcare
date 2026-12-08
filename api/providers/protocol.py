"""
api/providers/protocol.py — The one interface every AI call goes through (§9.5).
"""

from typing import Protocol


class ProviderError(Exception):
    """A live call failed (network, authentication or a malformed API reply)."""


class ProviderProtocol(Protocol):
    name: str       # "watsonx" or "sample"
    model_id: str   # the vision model ID, or "sample"

    def recognize(self, files: list[tuple[str, bytes]]) -> dict:
        """
        Read medicine labels.

        Each file is (filename, raw_bytes).
        Returns {"source": "live" | "sample", "results": [<§9.1 objects>]},
        one result per file, in the same order.

        A provider never raises on an unreadable label; it raises ProviderError
        only when the call itself fails. The route then falls back to the
        sample provider for the whole request.
        """
        ...

    def explain(self, names: list[str], retry: bool = False) -> dict:
        """
        Match confirmed generic names to the guidance library (§9.2).

        Returns {"source": "live" | "sample",
                 "results": {<name>: {"id": "<library id or NONE>", "x": "<one sentence>"}}}
        with one entry per name. `retry` is true on the one retry after an
        answer that was too long (PLAN-M2 R5). The provider proposes; the route
        checks. Raises ProviderError only when the call itself fails.
        """
        ...

    def plan(self, context: dict, retry: bool = False) -> dict:
        """
        Write today's plan (§9.2).

        `context` is built by the program (api/routes/plan.py).
        Returns {"source": "live" | "sample", "push_text": "<one sentence>",
                 "actions": ["<action>", "<action>", "<action>"]}.
        Raises ProviderError only when the call itself fails.
        """
        ...
