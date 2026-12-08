"""
Fixtures for the API tests (M1 and M2).

The test suite must never make a live call or read real credentials. The
.env file is not loaded, and every WATSONX_ variable is removed for each test.
"""

import os

os.environ["HEATCARE_SKIP_DOTENV"] = "1"

import pytest

_VARS = (
    "WATSONX_API_KEY", "WATSONX_URL", "WATSONX_PROJECT_ID",
    "WATSONX_VISION_MODEL_ID", "WATSONX_TEXT_MODEL_ID",
    "HEATCARE_PROVIDER", "RECOGNIZE_SECOND_OPINION",
    "SECOND_API_KEY", "SECOND_VISION_MODEL_ID", "SECOND_TEXT_MODEL_ID",
    "CLOUD_API_KEY", "CLOUD_VISION_MODEL_ID", "CLOUD_TEXT_MODEL_ID",
    "CLOUD_SPEND_CAP_USD", "HEATCARE_USAGE_FILE", "HEATCARE_SESSIONS",
)

# The smallest files the endpoint accepts: it checks only the first bytes.
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 16


@pytest.fixture(autouse=True)
def no_credentials(monkeypatch):
    for name in _VARS:
        monkeypatch.delenv(name, raising=False)


class FakeProvider:
    """A stand-in for a live provider: returns what the test gives it."""
    name = "watsonx"
    model_id = "fake/model"
    second_opinion = False

    def __init__(self, results=None, error=None, explain=None, plan=None):
        self.results = results or []
        self.error = error
        self.calls = 0
        # M2: a list of replies, used in order; the last one is repeated.
        # A reply that is an exception is raised.
        self.explain_replies = list(explain or [])
        self.plan_replies = list(plan or [])
        self.explain_calls = []     # the value of `retry` for each call
        self.plan_calls = []

    def _next(self, replies):
        if self.error:
            raise self.error
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    def explain(self, names, retry=False):
        self.explain_calls.append(retry)
        return {"source": "live", "results": self._next(self.explain_replies)}

    def plan(self, context, retry=False):
        self.plan_calls.append(retry)
        return {"source": "live", **self._next(self.plan_replies)}

    def recognize(self, files):
        self.calls += 1
        if self.error:
            raise self.error
        return {"source": "live", "results": [dict(r) for r in self.results]}


@pytest.fixture
def png():
    return PNG_BYTES


@pytest.fixture
def make_client():
    """make_client(provider=None) -> TestClient on a fresh app."""
    from fastapi.testclient import TestClient
    from api.main import create_app

    def _make(provider=None):
        return TestClient(create_app(provider))
    return _make


def pytest_configure(config):
    config.addinivalue_line("markers", "no_key: the demo session is set up with a neighbor who has no key")
