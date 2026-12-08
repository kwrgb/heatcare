"""
tests/test_health.py — GET /api/health (§14.2, PLAN-M1 R11).
"""

from api.providers import ProviderError
from tests.conftest import FakeProvider, PNG_BYTES


def test_health_returns_ok(make_client):
    response = make_client().get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_provider_is_sample_without_credentials(make_client):
    assert make_client().get("/api/health").json()["provider"] == "sample"


def test_health_live_call_succeeded_is_null_for_sample(make_client):
    client = make_client()
    client.post("/api/recognize", files=[("files", ("bottle-1.png", PNG_BYTES, "image/png"))])
    assert client.get("/api/health").json()["live_call_succeeded"] is None


def test_health_live_call_succeeded_is_null_before_any_live_call(make_client):
    body = make_client(FakeProvider()).get("/api/health").json()
    assert body["provider"] == "watsonx"
    assert body["live_call_succeeded"] is None


def test_health_reports_true_after_a_live_call(make_client):
    good = {"label_text": "LASIX 20 MG", "standard_name": "furosemide", "strength": "20 mg",
            "guessed": False, "unreadable": False, "note": "Brand name read from label"}
    client = make_client(FakeProvider(results=[good]))
    client.post("/api/recognize", files=[("files", ("a.png", PNG_BYTES, "image/png"))])
    assert client.get("/api/health").json()["live_call_succeeded"] is True


def test_health_reports_false_after_a_failed_live_call(make_client):
    client = make_client(FakeProvider(error=ProviderError("chat request failed: HTTP 500")))
    client.post("/api/recognize", files=[("files", ("a.png", PNG_BYTES, "image/png"))])
    assert client.get("/api/health").json()["live_call_succeeded"] is False


def test_health_makes_no_model_call(make_client):
    provider = FakeProvider()
    client = make_client(provider)
    client.get("/api/health")
    client.get("/api/health")
    assert provider.calls == 0


def test_health_reports_model_and_second_opinion(make_client):
    body = make_client(FakeProvider()).get("/api/health").json()
    assert body["model_id"] == "fake/model"
    assert body["second_opinion"] is False
