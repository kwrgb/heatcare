"""
tests/test_provider_watsonx.py — The watsonx provider, with the HTTP layer mocked
(§9.5; PLAN-M1 G-10, G-11, R1, R2, R4, R5, R6). No test makes a real call.
"""

import base64
import json

import httpx
import pytest

from api.providers import ProviderError, SampleProvider, WatsonxProvider, get_provider
from api.providers import watsonx as wx
from tests.conftest import JPEG_BYTES, PNG_BYTES

KEY = "test-key-not-a-real-credential"
GOOD = {"label_text": "LASIX 20 MG", "standard_name": "furosemide", "strength": "20 mg",
        "guessed": False, "unreadable": False, "note": "Brand name read from label"}


class FakeApi:
    """Stands in for IBM's token endpoint and the watsonx chat endpoint."""

    def __init__(self, replies=None, statuses=None, second_opinion="NO"):
        self.replies = list(replies) if replies is not None else None
        self.statuses = list(statuses or [])
        self.second_opinion = second_opinion
        self.token_requests = []
        self.chat_requests = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "iam.cloud.ibm.com":
            self.token_requests.append(request)
            return httpx.Response(200, json={"access_token": f"token-{len(self.token_requests)}",
                                             "expires_in": 3600})
        self.chat_requests.append(request)
        if self.statuses:
            status = self.statuses.pop(0)
            if status != 200:
                return httpx.Response(status, json={"errors": [{"message": "failed"}]})
        body = json.loads(request.content)
        prompt = body["messages"][0]["content"][1]["text"]
        if prompt == wx.SECOND_OPINION_PROMPT:
            content = self.second_opinion
        elif self.replies is None:
            content = json.dumps(GOOD)
        else:
            content = self.replies.pop(0)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    def recognize_requests(self):
        return [r for r in self.chat_requests
                if json.loads(r.content)["messages"][0]["content"][1]["text"] == wx.RECOGNIZE_PROMPT]


def make_provider(api: FakeApi, **kwargs) -> WatsonxProvider:
    client = httpx.Client(transport=httpx.MockTransport(api.handler))
    kwargs.setdefault("max_workers", 1)
    return WatsonxProvider(api_key=KEY, url="https://us-south.ml.cloud.ibm.com/",
                           project_id="project-123", model_id="vendor/vision-model",
                           client=client, **kwargs)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(wx.time, "sleep", lambda seconds: None)


# ---------------------------------------------------------------------------
# The request (G-10, G-11, R1)
# ---------------------------------------------------------------------------

def test_watsonx_constructs_image_message_correctly():
    api = FakeApi()
    make_provider(api).recognize([("a.png", PNG_BYTES), ("b.png", PNG_BYTES)])
    assert len(api.chat_requests) == 2          # one call per image
    request = api.chat_requests[0]
    assert request.url.path == "/ml/v1/text/chat"
    assert request.url.params["version"] == "2024-10-08"
    assert request.headers["Authorization"] == "Bearer token-1"
    body = json.loads(request.content)
    assert body["model_id"] == "vendor/vision-model"     # called by model ID, no deployment
    assert body["project_id"] == "project-123"
    assert body["temperature"] == 0
    assert "deployment_id" not in body
    message = body["messages"][0]
    assert message["role"] == "user"
    image, text = message["content"]
    assert image["type"] == "image_url"
    expected = "data:image/png;base64," + base64.b64encode(PNG_BYTES).decode("ascii")
    assert image["image_url"]["url"] == expected
    assert text == {"type": "text", "text": wx.RECOGNIZE_PROMPT}


def test_watsonx_data_uri_uses_the_real_content_type():
    api = FakeApi()
    make_provider(api).recognize([("named-as.png", JPEG_BYTES)])
    url = json.loads(api.chat_requests[0].content)["messages"][0]["content"][0]["image_url"]["url"]
    assert url.startswith("data:image/jpeg;base64,")


def test_watsonx_source_is_live():
    out = make_provider(FakeApi()).recognize([("a.png", PNG_BYTES)])
    assert out["source"] == "live"
    assert out["results"][0]["standard_name"] == "furosemide"
    assert out["results"][0]["file"] == "a.png"


def test_watsonx_keeps_results_in_request_order():
    replies = [json.dumps({**GOOD, "label_text": f"LABEL {n}"}) for n in range(4)]
    api = FakeApi(replies=replies)
    files = [(f"{n}.png", PNG_BYTES) for n in range(4)]
    results = make_provider(api).recognize(files)["results"]
    assert [r["file"] for r in results] == ["0.png", "1.png", "2.png", "3.png"]
    assert [r["label_text"] for r in results] == [f"LABEL {n}" for n in range(4)]


def test_prompt_forbids_completing_a_hidden_name():
    prompt = wx.RECOGNIZE_PROMPT
    assert "Do not complete, guess or infer a hidden name" in prompt
    for field in ("label_text", "standard_name", "strength", "guessed", "unreadable", "note"):
        assert field in prompt


# ---------------------------------------------------------------------------
# The token (R1)
# ---------------------------------------------------------------------------

def test_token_is_requested_once_and_reused():
    api = FakeApi()
    provider = make_provider(api)
    provider.recognize([("a.png", PNG_BYTES), ("b.png", PNG_BYTES)])
    provider.recognize([("c.png", PNG_BYTES)])
    assert len(api.token_requests) == 1
    form = api.token_requests[0].content.decode()
    assert "grant_type=urn%3Aibm%3Aparams%3Aoauth%3Agrant-type%3Aapikey" in form


def test_expired_token_is_requested_again():
    api = FakeApi()
    provider = make_provider(api)
    provider.recognize([("a.png", PNG_BYTES)])
    provider._token_expires_at = 0.0
    provider.recognize([("b.png", PNG_BYTES)])
    assert len(api.token_requests) == 2
    assert api.chat_requests[1].headers["Authorization"] == "Bearer token-2"


def test_a_401_gets_one_new_token_and_one_retry():
    api = FakeApi(statuses=[401, 200])
    out = make_provider(api).recognize([("a.png", PNG_BYTES)])
    assert out["source"] == "live"
    assert len(api.token_requests) == 2
    assert len(api.chat_requests) == 2


def test_the_key_is_sent_only_to_the_token_endpoint():
    api = FakeApi()
    make_provider(api).recognize([("a.png", PNG_BYTES)])
    for request in api.chat_requests:
        assert KEY not in request.content.decode()
        assert KEY not in str(request.headers)
        assert KEY not in str(request.url)


# ---------------------------------------------------------------------------
# Failures (R6: the provider raises; the route falls back to sample)
# ---------------------------------------------------------------------------

def test_failed_chat_call_raises_provider_error_without_the_key():
    api = FakeApi(statuses=[400])
    with pytest.raises(ProviderError) as info:
        make_provider(api).recognize([("a.png", PNG_BYTES)])
    assert "HTTP 400" in str(info.value)
    assert KEY not in str(info.value)


def test_failed_token_call_raises_provider_error_without_the_key():
    def handler(request):
        return httpx.Response(400, json={"errorMessage": "Provided API key could not be found"})
    provider = WatsonxProvider(KEY, "https://x.example", "p", "m",
                               client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(ProviderError) as info:
        provider.recognize([("a.png", PNG_BYTES)])
    assert KEY not in str(info.value)


def test_network_error_raises_provider_error():
    def handler(request):
        raise httpx.ConnectError("no route")
    provider = WatsonxProvider(KEY, "https://x.example", "p", "m",
                               client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(ProviderError):
        provider.recognize([("a.png", PNG_BYTES)])


def test_rate_limit_is_retried():
    api = FakeApi(statuses=[429, 503, 200])
    out = make_provider(api).recognize([("a.png", PNG_BYTES)])
    assert out["results"][0]["standard_name"] == "furosemide"
    assert len(api.chat_requests) == 3


def test_retries_stop_after_the_limit():
    api = FakeApi(statuses=[429, 429, 429, 429])
    with pytest.raises(ProviderError):
        make_provider(api).recognize([("a.png", PNG_BYTES)])
    assert len(api.chat_requests) == 3


def test_one_failed_image_fails_the_whole_request():
    api = FakeApi(statuses=[200, 400])
    with pytest.raises(ProviderError):
        make_provider(api).recognize([("a.png", PNG_BYTES), ("b.png", PNG_BYTES)])


def test_malformed_api_reply_raises_provider_error():
    def handler(request):
        if request.url.host == "iam.cloud.ibm.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        return httpx.Response(200, json={"unexpected": True})
    provider = WatsonxProvider(KEY, "https://x.example", "p", "m",
                               client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(ProviderError):
        provider.recognize([("a.png", PNG_BYTES)])


def test_repr_does_not_show_the_key():
    assert KEY not in repr(make_provider(FakeApi()))


# ---------------------------------------------------------------------------
# R5: output that is not valid JSON becomes an unreadable result
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("reply", [
    "The label says SERTRALINE 50 MG.", "", "```json\nnot json\n```", "[1, 2, 3]",
    '{"label_text": "SERTRALINE 50 MG", "standard_name": "sertraline"',
])
def test_reply_that_is_not_json_becomes_unreadable(reply):
    out = make_provider(FakeApi(replies=[reply])).recognize([("a.png", PNG_BYTES)])
    assert out["source"] == "live"              # not an exception, not a fallback to sample
    result = out["results"][0]
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True
    assert result["note"] == wx.NOTE_NOT_JSON
    assert "sertraline" not in str(result).lower()


@pytest.mark.parametrize("wrap", [
    "```json\n{}\n```", "```\n{}\n```", "Here is the result:\n{}\nDone.", "  {}  "])
def test_json_inside_code_fences_or_text_is_parsed(wrap):
    reply = wrap.replace("{}", json.dumps(GOOD))
    out = make_provider(FakeApi(replies=[reply])).recognize([("a.png", PNG_BYTES)])
    assert out["results"][0]["standard_name"] == "furosemide"


# ---------------------------------------------------------------------------
# R4: the optional occlusion second opinion
# ---------------------------------------------------------------------------

def test_without_second_opinion_there_is_one_call_per_image():
    api = FakeApi()
    provider = make_provider(api, second_opinion=False)
    provider.recognize([("a.png", PNG_BYTES)])
    assert len(api.chat_requests) == 1


def test_second_opinion_question_asks_for_one_word():
    assert "covered, torn, blurred or missing" in wx.SECOND_OPINION_PROMPT
    assert "YES or NO" in wx.SECOND_OPINION_PROMPT


def test_second_opinion_makes_a_second_call_per_image():
    api = FakeApi(second_opinion="NO")
    out = make_provider(api, second_opinion=True).recognize(
        [("a.png", PNG_BYTES), ("b.png", PNG_BYTES)])
    assert len(api.chat_requests) == 4
    assert len(api.recognize_requests()) == 2
    assert out["results"][0]["guessed"] is False
    assert out["results"][0]["standard_name"] == "furosemide"


@pytest.mark.parametrize("answer", ["YES", "yes", "Yes.", "", "Maybe", "NO, but one letter is covered",
                                    "I am not sure", "NO YES"])
def test_second_opinion_anything_but_exactly_no_forces_guessed(answer):
    from api.routes.recognize import program_check
    api = FakeApi(second_opinion=answer)
    result = make_provider(api, second_opinion=True).recognize([("a.png", PNG_BYTES)])["results"][0]
    assert result["guessed"] is True and result["unreadable"] is True
    assert program_check(result)["standard_name"] is None


@pytest.mark.parametrize("answer", ["NO", "no", " No. ", "NO!"])
def test_second_opinion_exactly_no_leaves_the_reading(answer):
    api = FakeApi(second_opinion=answer)
    result = make_provider(api, second_opinion=True).recognize([("a.png", PNG_BYTES)])["results"][0]
    assert result["guessed"] is False


# ---------------------------------------------------------------------------
# get_provider (R2)
# ---------------------------------------------------------------------------

def _set_all(monkeypatch):
    monkeypatch.setenv("WATSONX_API_KEY", KEY)
    monkeypatch.setenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
    monkeypatch.setenv("WATSONX_PROJECT_ID", "project-123")
    monkeypatch.setenv("WATSONX_VISION_MODEL_ID", "vendor/vision-model")


def test_get_provider_returns_sample_without_key():
    assert isinstance(get_provider(), SampleProvider)


def test_get_provider_returns_watsonx_with_key(monkeypatch):
    _set_all(monkeypatch)
    provider = get_provider()
    assert isinstance(provider, WatsonxProvider)
    assert provider.model_id == "vendor/vision-model"
    assert provider.second_opinion is True      # the safe setting is the default


def test_get_provider_returns_sample_without_vision_model_id(monkeypatch):
    _set_all(monkeypatch)
    monkeypatch.delenv("WATSONX_VISION_MODEL_ID")
    assert isinstance(get_provider(), SampleProvider)


@pytest.mark.parametrize("name", ["WATSONX_API_KEY", "WATSONX_URL", "WATSONX_PROJECT_ID"])
def test_get_provider_returns_sample_when_any_required_setting_is_blank(monkeypatch, name):
    _set_all(monkeypatch)
    monkeypatch.setenv(name, "   ")
    assert isinstance(get_provider(), SampleProvider)


def test_get_provider_can_be_forced_to_sample(monkeypatch):
    _set_all(monkeypatch)
    monkeypatch.setenv("HEATCARE_PROVIDER", "sample")
    assert isinstance(get_provider(), SampleProvider)


@pytest.mark.parametrize("value,expected", [("0", False), ("1", True), ("", True), ("off", True)])
def test_get_provider_reads_the_second_opinion_setting(monkeypatch, value, expected):
    """Only RECOGNIZE_SECOND_OPINION=0 turns the second call off."""
    _set_all(monkeypatch)
    monkeypatch.setenv("RECOGNIZE_SECOND_OPINION", value)
    assert get_provider().second_opinion is expected


def test_env_file_is_not_loaded_during_tests(tmp_path):
    from api.settings import load_env_file
    env_file = tmp_path / ".env"
    env_file.write_text("WATSONX_API_KEY=should-not-load\n")
    assert load_env_file(env_file) == []


def test_env_file_loader_sets_only_unset_names(tmp_path, monkeypatch):
    import os
    from api.settings import load_env_file
    monkeypatch.delenv("HEATCARE_SKIP_DOTENV")
    monkeypatch.setenv("WATSONX_URL", "https://already.set")
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nWATSONX_URL=https://from.file\nWATSONX_PROJECT_ID='abc'\n\nbroken line\n")
    assert load_env_file(env_file) == ["WATSONX_PROJECT_ID"]
    assert os.environ["WATSONX_URL"] == "https://already.set"
    assert os.environ["WATSONX_PROJECT_ID"] == "abc"
    monkeypatch.delenv("WATSONX_PROJECT_ID")


# ---------------------------------------------------------------------------
# Through the route: the Dec 1 case end to end
# ---------------------------------------------------------------------------

def test_route_refuses_a_name_the_live_model_completed(make_client):
    """The model marks the gap, says nothing is guessed, and names the medicine anyway."""
    reply = json.dumps({"label_text": "SER…LINE 50 MG", "standard_name": "sertraline",
                        "strength": "50 mg", "guessed": False, "unreadable": False,
                        "note": "One letter is obscured; the name appears to be SERTRALINE"})
    client = make_client(make_provider(FakeApi(replies=[reply])))
    body = client.post("/api/recognize",
                       files=[("files", ("bottle-6.png", PNG_BYTES, "image/png"))]).json()
    assert body["source"] == "live"
    result = body["results"][0]
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True
    assert "sertraline" not in json.dumps(result).lower()


def test_route_falls_back_to_sample_when_the_live_call_fails(make_client):
    client = make_client(make_provider(FakeApi(statuses=[500, 500, 500])))
    body = client.post("/api/recognize",
                       files=[("files", ("bottle-1.png", PNG_BYTES, "image/png"))]).json()
    assert body["source"] == "sample"
    assert client.get("/api/health").json()["live_call_succeeded"] is False
