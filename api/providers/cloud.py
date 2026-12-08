"""
api/providers/cloud.py — The same live calls through the Google cloud model API.

Added Dec 2. The organizers allow any model or API inside the product, and the
watsonx.ai trial quota ran out on Dec 1, so the live demo uses this provider.
It is the watsonx provider with a different address, request shape and key
handling, plus a local spending cap. The prompts, the second "is anything
hidden?" call, the text calls and every program check are the same code.

The API key is read from the environment and never logged or printed.
"""

import json
import threading
import time
from collections import deque
from pathlib import Path

from api.providers.protocol import ProviderError
from api.providers.watsonx import WatsonxProvider
from api.settings import ROOT, env, second_opinion_enabled

# Google's OpenAI-compatible endpoint (confirmed with a live call on Dec 2, 2026).
CLOUD_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
# Model IDs confirmed against the account's model list on Dec 2, 2026.
DEFAULT_VISION_MODEL = "cloud-model-lite"
DEFAULT_TEXT_MODEL = "cloud-model-lite"

# Some Cloud models think before they answer, and the thinking counts against
# max_tokens: with the limit the other providers use, a reply was cut off after
# 12 tokens (Dec 2). The limit sent is therefore raised by this much.
THINKING_HEADROOM = 2000

# Spending cap (the team's rule: at most 5 US dollars on this key). The spend is
# an estimate kept in a local file. It is priced well above any Flash model's
# list price on purpose, so the estimate runs high and the cap is reached early.
DEFAULT_CAP_USD = 5.0
PRICE_IN_PER_MILLION = 1.00
PRICE_OUT_PER_MILLION = 6.00
USAGE_FILE = ROOT / ".heatcare_usage.json"

# Calls allowed in any 60 seconds. On Dec 2 the account answered HTTP 429 at call
# 33 of one run and at call 18 of the next. A run of six bottles (12 calls, then
# explain and plan) goes through without waiting; a long evaluation pauses when
# the window is full.
DEFAULT_CALLS_PER_MINUTE = 15
# After a 429 the limit needs time to clear: wait 20, 40, then 60 seconds.
RATE_LIMIT_WAIT = 20.0

_usage_lock = threading.Lock()


def read_usage(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class CloudProvider(WatsonxProvider):
    name = "cloud"

    def __init__(self, api_key: str, model_id: str = DEFAULT_VISION_MODEL,
                 text_model_id: str | None = DEFAULT_TEXT_MODEL, second_opinion: bool = False,
                 client=None, max_workers: int = 2, retries: int = 4, url: str = CLOUD_URL,
                 cap_usd: float = DEFAULT_CAP_USD, usage_path: Path | None = None,
                 calls_per_minute: int = DEFAULT_CALLS_PER_MINUTE):
        super().__init__(api_key=api_key, url=url, project_id="not-used", model_id=model_id,
                         second_opinion=second_opinion, client=client, max_workers=max_workers,
                         retries=retries, text_model_id=text_model_id)
        self.cap_usd = cap_usd
        self._usage_path = Path(usage_path) if usage_path else USAGE_FILE
        self.calls_per_minute = max(1, int(calls_per_minute))
        self._recent_calls = deque()
        self._rate_lock = threading.Lock()

    def __repr__(self) -> str:  # never show the key
        return f"CloudProvider(model_id={self.model_id!r})"

    @classmethod
    def from_env(cls) -> "CloudProvider":
        if not env("CLOUD_API_KEY"):
            raise ProviderError("missing settings: CLOUD_API_KEY")
        try:
            cap = float(env("CLOUD_SPEND_CAP_USD") or DEFAULT_CAP_USD)
        except ValueError:
            cap = DEFAULT_CAP_USD
        return cls(
            api_key=env("CLOUD_API_KEY"),
            model_id=env("CLOUD_VISION_MODEL_ID") or DEFAULT_VISION_MODEL,
            text_model_id=env("CLOUD_TEXT_MODEL_ID") or DEFAULT_TEXT_MODEL,
            second_opinion=second_opinion_enabled(),
            cap_usd=cap,
            usage_path=env("HEATCARE_USAGE_FILE") or None,
            calls_per_minute=int(env("CLOUD_CALLS_PER_MINUTE") or DEFAULT_CALLS_PER_MINUTE)
            if (env("CLOUD_CALLS_PER_MINUTE") or "1").isdigit() else DEFAULT_CALLS_PER_MINUTE,
        )

    # -- the three differences from watsonx ------------------------------------

    def _bearer(self, force_new: bool = False) -> str:
        return self._api_key

    def _chat_url(self) -> str:
        return f"{self._url}/chat/completions"

    def _chat_params(self) -> dict | None:
        return None

    def _payload(self, messages: list, max_tokens: int, model_id: str) -> dict:
        return {"model": model_id, "messages": messages,
                "max_tokens": max_tokens + THINKING_HEADROOM, "temperature": 0}

    # -- spending cap -------------------------------------------------------------

    def spent_usd(self) -> float:
        return float(read_usage(self._usage_path).get("estimated_usd", 0.0))

    def _before_call(self) -> None:
        if self.spent_usd() >= self.cap_usd:
            raise ProviderError(f"spending cap reached: about {self.cap_usd:.2f} US dollars "
                                "(estimate; see .heatcare_usage.json)")
        self._wait_for_a_slot()

    def _retry_wait(self, status: int, attempt: int) -> float:
        if status == 429:
            return min(RATE_LIMIT_WAIT * attempt, 60.0)
        return 1.5 * attempt

    def _wait_for_a_slot(self) -> None:
        """Keep to calls_per_minute in any 60 seconds; wait when the window is full."""
        with self._rate_lock:
            now = time.monotonic()
            while self._recent_calls and now - self._recent_calls[0] >= 60.0:
                self._recent_calls.popleft()
            if len(self._recent_calls) >= self.calls_per_minute:
                time.sleep(max(0.0, 60.0 - (now - self._recent_calls[0])) + 0.5)
                now = time.monotonic()
                while self._recent_calls and now - self._recent_calls[0] >= 60.0:
                    self._recent_calls.popleft()
            self._recent_calls.append(now)

    def _after_call(self, body: dict) -> None:
        usage = body.get("usage") if isinstance(body, dict) else None
        if not isinstance(usage, dict):
            return
        prompt = int(usage.get("prompt_tokens") or 0)
        total = int(usage.get("total_tokens") or 0)
        output = max(total - prompt, int(usage.get("completion_tokens") or 0))   # thinking included
        cost = prompt / 1e6 * PRICE_IN_PER_MILLION + output / 1e6 * PRICE_OUT_PER_MILLION
        with _usage_lock:
            data = read_usage(self._usage_path)
            data["calls"] = int(data.get("calls", 0)) + 1
            data["prompt_tokens"] = int(data.get("prompt_tokens", 0)) + prompt
            data["output_tokens"] = int(data.get("output_tokens", 0)) + output
            data["estimated_usd"] = round(float(data.get("estimated_usd", 0.0)) + cost, 6)
            data["note"] = ("Estimate only, priced above list price on purpose. "
                            "The real charge is on the Google account.")
            try:
                self._usage_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            except OSError:
                pass
