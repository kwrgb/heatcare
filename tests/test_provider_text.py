"""
tests/test_provider_text.py — The watsonx provider's text calls (explain and plan),
with the HTTP layer mocked (§9.2, §9.5; PLAN-M2 section 0). No test makes a real call.
"""

import json

import httpx
import pytest

from api.providers import ProviderError, SampleProvider, WatsonxProvider
from api.providers import watsonx as wx
from api.routes.plan import PlanBody, build_context
from api.texts import COMBO_ID, NOT_CHECKED_TEXT
from tests.test_plan import GOOD, SCENARIO, body_with

KEY = "test-key-not-a-real-credential"
EXPLAIN_REPLY = {"furosemide": {"id": "CDC-DIU", "x": "Can cause fluid loss in heat."},
                 "metformin": {"id": "NONE", "x": ""}}
CONTEXT = build_context(PlanBody(**SCENARIO))


class TextApi:
    """Stands in for IBM's token endpoint and the watsonx chat endpoint."""

    def __init__(self, replies=None, status=200):
        self.replies = list(replies or [])
        self.status = status
        self.chat_bodies = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "iam.cloud.ibm.com":
            return httpx.Response(200, json={"access_token": "token-1", "expires_in": 3600})
        self.chat_bodies.append(json.loads(request.content))
        if self.status != 200:
            return httpx.Response(self.status, json={"errors": [{"code": "token_quota_reached"}]})
        content = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    def prompts(self):
        return [body["messages"][0]["content"] for body in self.chat_bodies]


def make_provider(api: TextApi, text_model_id="vendor/text-model") -> WatsonxProvider:
    client = httpx.Client(transport=httpx.MockTransport(api.handler))
    return WatsonxProvider(api_key=KEY, url="https://us-south.ml.cloud.ibm.com/",
                           project_id="project-123", model_id="vendor/vision-model",
                           text_model_id=text_model_id, client=client, retries=1)


# -- explain ------------------------------------------------------------------------

def test_explain_makes_one_call_to_the_text_model():
    api = TextApi([json.dumps(EXPLAIN_REPLY)])
    out = make_provider(api).explain(["furosemide", "metformin"])
    assert out == {"source": "live", "results": EXPLAIN_REPLY}
    assert len(api.chat_bodies) == 1
    body = api.chat_bodies[0]
    assert body["model_id"] == "vendor/text-model"      # not the vision model
    assert body["project_id"] == "project-123" and body["temperature"] == 0
    assert isinstance(body["messages"][0]["content"], str)


def test_explain_prompt_holds_the_names_and_the_library_without_the_combination():
    prompt = wx.explain_prompt(["furosemide", "metformin"])
    assert '["furosemide", "metformin"]' in prompt
    for library_id in ("CDC-DIU", "CDC-ACE", "CDC-ARB", "CDC-APS", "CDC-SSRI", "CDC-ACH",
                       "CDC-LI", "CDC-BB"):
        assert f"{library_id} | " in prompt
    assert COMBO_ID not in prompt                          # the program's rule, never the model's
    assert "at most 22 words" in prompt


def test_explain_retry_adds_the_fixed_sentence_only():
    first, second = wx.explain_prompt(["furosemide"]), wx.explain_prompt(["furosemide"], retry=True)
    assert second.startswith(first) and "too long" in second[len(first):]
    api = TextApi([json.dumps({"furosemide": {"id": "CDC-DIU", "x": "x"}})])
    make_provider(api).explain(["furosemide"], retry=True)
    assert api.prompts() == [second]


def test_explain_accepts_a_fenced_reply():
    api = TextApi(["```json\n" + json.dumps(EXPLAIN_REPLY) + "\n```"])
    assert make_provider(api).explain(["furosemide", "metformin"])["results"] == EXPLAIN_REPLY


@pytest.mark.parametrize("reply", ["I cannot help with that.", "[1, 2]", ""])
def test_explain_reply_that_is_not_a_json_object_raises(reply):
    with pytest.raises(ProviderError):
        make_provider(TextApi([reply])).explain(["furosemide"])


def test_explain_without_a_text_model_raises_and_makes_no_call():
    api = TextApi([json.dumps(EXPLAIN_REPLY)])
    with pytest.raises(ProviderError, match="WATSONX_TEXT_MODEL_ID"):
        make_provider(api, text_model_id=None).explain(["furosemide"])
    assert api.chat_bodies == []


def test_explain_http_error_raises_without_the_key():
    with pytest.raises(ProviderError) as info:
        make_provider(TextApi(["{}"], status=403)).explain(["furosemide"])
    assert "403" in str(info.value) and KEY not in str(info.value)


def test_explain_empty_list_makes_no_call():
    api = TextApi(["{}"])
    assert make_provider(api).explain([]) == {"source": "live", "results": {}}
    assert api.chat_bodies == []


# -- plan ---------------------------------------------------------------------------

def test_plan_makes_one_call_and_returns_the_two_fields():
    api = TextApi([json.dumps({**GOOD, "extra": "ignored"})])
    out = make_provider(api).plan(CONTEXT)
    assert out == {"source": "live", "push_text": GOOD["push_text"], "actions": GOOD["actions"]}
    assert len(api.chat_bodies) == 1 and api.chat_bodies[0]["model_id"] == "vendor/text-model"


def test_plan_prompt_gives_the_facts_and_the_limits():
    prompt = wx.plan_prompt(CONTEXT)
    assert "at most 26 words" in prompt and "at most 16 words" in prompt
    assert '"medicines_needing_extra_care": 3' in prompt
    assert '"called": "Mom"' in prompt and '"city": "Mesa"' in prompt
    assert '"label": "Extreme"' in prompt and '"day": "Thu"' in prompt          # Thursday is today and the peak
    assert "furosemide" not in prompt                       # no medicine names in the plan prompt
    assert "tier_a_count" not in prompt and "matched_count" not in prompt


def test_plan_prompt_has_the_fluid_rule_only_with_a_fluid_limit():
    with_limit = wx.plan_prompt(CONTEXT)
    without = wx.plan_prompt(build_context(PlanBody(**body_with(situation={"has_fluid_limit": False}))))
    assert wx.FLUID_RULE in with_limit and wx.FLUID_RULE not in without
    assert wx.NO_FLUID_RULE in without


def test_plan_retry_adds_the_fixed_sentence_only():
    first, second = wx.plan_prompt(CONTEXT), wx.plan_prompt(CONTEXT, retry=True)
    assert second.startswith(first) and "too long" in second[len(first):]


def test_plan_reply_that_is_not_json_raises():
    with pytest.raises(ProviderError):
        make_provider(TextApi(["Here is your plan: call Mom."])).plan(CONTEXT)


def test_plan_missing_fields_are_left_for_the_route_to_reject():
    out = make_provider(TextApi([json.dumps({"push_text": "Major heat today."})])).plan(CONTEXT)
    assert out["actions"] is None


# -- settings -----------------------------------------------------------------------

def test_from_env_reads_the_text_model(monkeypatch):
    for name, value in [("WATSONX_API_KEY", KEY), ("WATSONX_URL", "https://example.test"),
                        ("WATSONX_PROJECT_ID", "p"), ("WATSONX_VISION_MODEL_ID", "v/vision"),
                        ("WATSONX_TEXT_MODEL_ID", "v/text")]:
        monkeypatch.setenv(name, value)
    assert WatsonxProvider.from_env().text_model_id == "v/text"


def test_text_model_is_optional_for_label_reading(monkeypatch):
    for name, value in [("WATSONX_API_KEY", KEY), ("WATSONX_URL", "https://example.test"),
                        ("WATSONX_PROJECT_ID", "p"), ("WATSONX_VISION_MODEL_ID", "v/vision")]:
        monkeypatch.setenv(name, value)
    provider = WatsonxProvider.from_env()
    assert provider.text_model_id is None and provider.model_id == "v/vision"


def test_health_reports_the_text_model(make_client):
    api = TextApi(["{}"])
    assert make_client(make_provider(api)).get("/api/health").json()["text_model_id"] == "vendor/text-model"
    assert make_client().get("/api/health").json()["text_model_id"] == "sample"
    assert api.chat_bodies == []


# -- the whole path: route, real provider class, mocked HTTP ---------------------

def test_route_explain_live_through_the_watsonx_provider(make_client):
    api = TextApi([json.dumps(EXPLAIN_REPLY)])
    body = make_client(make_provider(api)).post(
        "/api/explain", json={"medicines": ["furosemide", "metformin"]}).json()
    assert body["source"] == "live" and body["results"]["furosemide"]["tier"] == "A"


def test_route_explain_retries_once_through_the_watsonx_provider(make_client):
    long = {"furosemide": {"id": "CDC-DIU", "x": " ".join(["heat"] * 25)}}     # the Dec 1 finding
    short = {"furosemide": {"id": "CDC-DIU", "x": "Can cause fluid loss in heat."}}
    api = TextApi([json.dumps(long), json.dumps(short)])
    body = make_client(make_provider(api)).post("/api/explain", json={"medicines": ["furosemide"]}).json()
    assert body["source"] == "live" and len(api.chat_bodies) == 2
    assert "too long" in api.prompts()[1] and "too long" not in api.prompts()[0]


def test_route_plan_live_through_the_watsonx_provider(make_client):
    api = TextApi([json.dumps(GOOD)])
    body = make_client(make_provider(api)).post("/api/plan", json=SCENARIO).json()
    assert body["source"] == "live" and body["actions"] == GOOD["actions"]


def test_route_quota_error_answers_from_sample(make_client):
    # The state of the account on Dec 1: HTTP 403 token_quota_reached.
    client = make_client(make_provider(TextApi(["{}"], status=403)))
    assert client.post("/api/explain", json={"medicines": ["furosemide"]}).json()["source"] == "sample"
    assert client.post("/api/plan", json=SCENARIO).json()["source"] == "sample"


# -- sample provider ------------------------------------------------------------------

def test_sample_provider_explain_and_plan_are_labeled_sample():
    sample = SampleProvider()
    assert sample.explain(["furosemide"])["source"] == "sample"
    assert sample.plan(CONTEXT)["source"] == "sample"
    assert sample.explain(["warfarin"])["results"]["warfarin"]["x"] == NOT_CHECKED_TEXT
