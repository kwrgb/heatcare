"""
tests/test_provider_cloud.py — The Cloud provider (added Dec 2), with the HTTP layer
mocked: its address and request shape, the room left for thinking, and the local
spending cap. No test makes a real call.
"""

import json

import httpx
import pytest

from api.providers import CloudProvider, ProviderError, SampleProvider, get_provider
from api.providers import watsonx as wx
from api.providers.cloud import (DEFAULT_TEXT_MODEL, DEFAULT_VISION_MODEL, PRICE_IN_PER_MILLION,
                                  PRICE_OUT_PER_MILLION, THINKING_HEADROOM, read_usage)
from eval.run_eval import results_filename
from tests.conftest import PNG_BYTES
from tests.test_plan import GOOD, SCENARIO

KEY = "test-key-not-a-real-credential"
LABEL = {"label_text": "LASIX 20 MG", "standard_name": "furosemide", "strength": "20 mg",
         "guessed": False, "unreadable": False, "note": "Brand name read from label"}


class CloudApi:
    def __init__(self, replies=None, statuses=None, usage=None, second_opinion="NO"):
        self.replies = list(replies or ["```json\n" + json.dumps(LABEL) + "\n```"])
        self.statuses = list(statuses or [])
        self.usage = usage if usage is not None else {"prompt_tokens": 1500, "completion_tokens": 70,
                                                      "total_tokens": 1570}
        self.second_opinion = second_opinion
        self.requests = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.statuses:
            status = self.statuses.pop(0)
            if status != 200:
                return httpx.Response(status, json=[{"error": {"code": status}}])
        content = json.loads(request.content)["messages"][0]["content"]
        if isinstance(content, list) and content[1]["text"] == wx.SECOND_OPINION_PROMPT:
            reply = self.second_opinion
        else:
            reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}], "usage": self.usage})

    def bodies(self):
        return [json.loads(r.content) for r in self.requests]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(wx.time, "sleep", lambda seconds: None)


@pytest.fixture
def usage_file(tmp_path):
    return tmp_path / "usage.json"


def make_provider(api: CloudApi, usage_file, **kwargs) -> CloudProvider:
    client = httpx.Client(transport=httpx.MockTransport(api.handler))
    return CloudProvider(api_key=KEY, client=client, usage_path=usage_file, **kwargs)


# -- request ---------------------------------------------------------------------------

def test_cloud_request_goes_to_its_own_address_with_its_own_shape(usage_file):
    api = CloudApi()
    out = make_provider(api, usage_file).recognize([("a.png", PNG_BYTES)])
    assert out["source"] == "live" and out["results"][0]["standard_name"] == "furosemide"   # fenced JSON is read
    request = api.requests[0]
    assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    assert KEY not in str(request.url)                       # the key is never put in the address
    body = api.bodies()[0]
    assert body["model"] == DEFAULT_VISION_MODEL and body["temperature"] == 0
    assert "model_id" not in body and "project_id" not in body


def test_cloud_leaves_room_for_thinking_in_every_call(usage_file):
    api = CloudApi()
    make_provider(api, usage_file, second_opinion=True).recognize([("a.png", PNG_BYTES)])
    limits = [b["max_tokens"] for b in api.bodies()]
    assert limits == [300 + THINKING_HEADROOM, 5 + THINKING_HEADROOM]


def test_cloud_uses_the_same_prompts_as_watsonx(usage_file):
    api = CloudApi()
    make_provider(api, usage_file, second_opinion=True).recognize([("a.png", PNG_BYTES)])
    prompts = [b["messages"][0]["content"][1]["text"] for b in api.bodies()]
    assert prompts == [wx.RECOGNIZE_PROMPT, wx.SECOND_OPINION_PROMPT]


def test_cloud_empty_reply_is_unreadable_not_a_guess(usage_file):
    # What a cut-off reply looks like: no usable content.
    api = CloudApi(replies=['```json\n{\n  "label_text": "'])
    result = make_provider(api, usage_file).recognize([("a.png", PNG_BYTES)])["results"][0]
    assert result["standard_name"] is None and result["unreadable"] is True


def test_cloud_retries_high_demand_then_succeeds(usage_file):
    api = CloudApi(statuses=[503, 503, 200])       # seen on Dec 2: "experiencing high demand"
    assert make_provider(api, usage_file).recognize([("a.png", PNG_BYTES)])["source"] == "live"
    assert len(api.requests) == 3


def test_cloud_http_error_raises_without_the_key(usage_file):
    with pytest.raises(ProviderError) as info:
        make_provider(CloudApi(statuses=[403]), usage_file).recognize([("a.png", PNG_BYTES)])
    assert "403" in str(info.value) and KEY not in str(info.value)
    assert KEY not in repr(make_provider(CloudApi(), usage_file))


def test_cloud_text_calls_use_the_text_model(usage_file):
    api = CloudApi(replies=[json.dumps(GOOD)])
    provider = make_provider(api, usage_file, text_model_id="cloud-text-test")
    assert provider.plan({"situation": {"has_fluid_limit": True}})["actions"] == GOOD["actions"]
    assert api.bodies()[0]["model"] == "cloud-text-test"


# -- spending cap -------------------------------------------------------------------------

def test_cloud_records_every_call_in_the_usage_file(usage_file):
    api = CloudApi(usage={"prompt_tokens": 1_000_000, "completion_tokens": 100_000, "total_tokens": 1_100_000})
    provider = make_provider(api, usage_file)
    provider.recognize([("a.png", PNG_BYTES)])
    data = read_usage(usage_file)
    assert data["calls"] == 1 and data["prompt_tokens"] == 1_000_000 and data["output_tokens"] == 100_000
    assert data["estimated_usd"] == pytest.approx(PRICE_IN_PER_MILLION + 0.1 * PRICE_OUT_PER_MILLION)
    assert provider.spent_usd() == data["estimated_usd"]


def test_cloud_counts_thinking_tokens_as_output(usage_file):
    # Dec 2: prompt 1524, visible reply 12, total 1820. The other 284 were thinking.
    api = CloudApi(usage={"prompt_tokens": 1524, "completion_tokens": 12, "total_tokens": 1820})
    make_provider(api, usage_file).recognize([("a.png", PNG_BYTES)])
    assert read_usage(usage_file)["output_tokens"] == 296


def test_cloud_refuses_to_call_once_the_cap_is_reached(usage_file):
    usage_file.write_text(json.dumps({"estimated_usd": 5.0}), encoding="utf-8")
    api = CloudApi()
    with pytest.raises(ProviderError, match="spending cap"):
        make_provider(api, usage_file).recognize([("a.png", PNG_BYTES)])
    assert api.requests == []                               # nothing was sent


def test_cloud_cap_stops_a_run_part_way(usage_file):
    api = CloudApi(usage={"prompt_tokens": 2_000_000, "completion_tokens": 0, "total_tokens": 2_000_000})
    provider = make_provider(api, usage_file, cap_usd=5.0, max_workers=1)
    with pytest.raises(ProviderError, match="spending cap"):
        provider.recognize([(f"{i}.png", PNG_BYTES) for i in range(6)])
    assert len(api.requests) == 3                           # 2 + 2 + 2 dollars, then refused


def test_cloud_cap_sends_the_request_to_sample_and_says_so(make_client, usage_file):
    usage_file.write_text(json.dumps({"estimated_usd": 9.9}), encoding="utf-8")
    api = CloudApi()
    client = make_client(make_provider(api, usage_file))
    assert client.post("/api/plan", json=SCENARIO).json()["source"] == "sample"
    assert api.requests == []


def test_cloud_cap_and_usage_file_come_from_the_environment(monkeypatch, usage_file):
    for name, value in [("HEATCARE_PROVIDER", "cloud"), ("CLOUD_API_KEY", KEY),
                        ("CLOUD_SPEND_CAP_USD", "1.5"), ("HEATCARE_USAGE_FILE", str(usage_file))]:
        monkeypatch.setenv(name, value)
    provider = get_provider()
    assert isinstance(provider, CloudProvider) and provider.cap_usd == 1.5
    assert (provider.model_id, provider.text_model_id) == (DEFAULT_VISION_MODEL, DEFAULT_TEXT_MODEL)
    assert provider.second_opinion is True


def test_cloud_default_cap_is_five_dollars(usage_file):
    assert make_provider(CloudApi(), usage_file).cap_usd == 5.0


# -- pace -------------------------------------------------------------------------------------

def test_cloud_waits_when_the_minute_is_full(usage_file, monkeypatch):
    from api.providers import cloud
    clock = {"now": 1000.0}
    waits = []

    def fake_sleep(seconds):
        waits.append(seconds)
        clock["now"] += seconds

    monkeypatch.setattr(cloud.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(cloud.time, "sleep", fake_sleep)
    api = CloudApi()
    provider = make_provider(api, usage_file, calls_per_minute=3, max_workers=1)
    provider.recognize([(f"{i}.png", PNG_BYTES) for i in range(4)])
    assert len(api.requests) == 4
    assert waits == [60.5]                    # three calls at once, then one wait before the fourth


def test_cloud_waits_longer_after_a_rate_limit_than_after_a_busy_server(usage_file):
    provider = make_provider(CloudApi(), usage_file)
    assert [provider._retry_wait(429, n) for n in (1, 2, 3, 4)] == [20.0, 40.0, 60.0, 60.0]
    assert provider._retry_wait(503, 2) == 3.0


def test_cloud_six_bottles_with_the_second_call_do_not_wait(usage_file, monkeypatch):
    from api.providers import cloud
    waits = []
    monkeypatch.setattr(cloud.time, "sleep", lambda seconds: waits.append(seconds))
    api = CloudApi()
    provider = make_provider(api, usage_file, second_opinion=True)
    provider.recognize([(f"bottle-{i}.png", PNG_BYTES) for i in range(1, 7)])
    assert len(api.requests) == 12 and waits == []


# -- choosing the provider ------------------------------------------------------------------

def test_get_provider_cloud_without_a_key_is_sample(monkeypatch):
    monkeypatch.setenv("HEATCARE_PROVIDER", "cloud")
    assert isinstance(get_provider(), SampleProvider)


def test_get_provider_cloud_key_alone_does_not_change_the_default(monkeypatch):
    monkeypatch.setenv("CLOUD_API_KEY", KEY)
    assert isinstance(get_provider(), SampleProvider)


def test_results_file_of_a_cloud_run_carries_the_provider_name():
    name = results_filename("2026-12-02", "cloud-model-lite", second_opinion=True, provider="cloud")
    assert name == "2026-12-02_cloud-api__cloud-model-lite_second-opinion.json"
