"""
tests/test_live_check_m2.py — The optional live-check script and its E4 set
(PLAN-M2 T5). The script itself is never run with --run in a test.
"""

import json

from api.settings import ROOT
from api.texts import model_ids
from scripts import live_check_m2


def expected() -> dict:
    return json.loads((ROOT / "eval" / "explain_expected.json").read_text(encoding="utf-8"))["expected"]


def test_e4_set_has_twenty_names_with_valid_ids():
    data = expected()
    assert len(data) == 20
    assert all(i == "NONE" or i in model_ids() for i in data.values())
    assert all(name == name.lower() and name.isalpha() for name in data)


def test_e4_set_covers_every_class_the_model_may_choose():
    assert set(expected().values()) == {*model_ids(), "NONE"}


def test_e4_set_agrees_with_the_scenario():
    data = expected()
    for name, want in live_check_m2.SCENARIO_IDS.items():
        assert data[name] == want


def test_live_check_without_run_makes_no_call(capsys, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("a provider was created without --run")
    monkeypatch.setattr(live_check_m2, "get_provider", boom)
    assert live_check_m2.main([]) == 0
    assert "3 live text calls" in capsys.readouterr().out


def test_live_check_with_run_and_no_credentials_stops_before_any_call(capsys):
    assert live_check_m2.main(["--run"]) == 2
    assert "Not started" in capsys.readouterr().out


def test_live_check_writes_no_file_when_an_answer_is_not_live(monkeypatch, tmp_path, capsys):
    from api.providers import ProviderError

    class Failing:
        name = "watsonx"
        text_model_id = "vendor/text"

        def explain(self, names, retry=False):
            raise ProviderError("chat request failed: HTTP 403")

        def plan(self, context, retry=False):
            raise ProviderError("chat request failed: HTTP 403")

    monkeypatch.setattr(live_check_m2, "get_provider", lambda: Failing())
    monkeypatch.setattr(live_check_m2, "ROOT", tmp_path)
    (tmp_path / "eval" / "results").mkdir(parents=True)
    (tmp_path / "eval" / "explain_expected.json").write_text(
        (ROOT / "eval" / "explain_expected.json").read_text(encoding="utf-8"), encoding="utf-8")
    assert live_check_m2.main(["--run"]) == 1
    assert list((tmp_path / "eval" / "results").iterdir()) == []
    assert "No results file was written" in capsys.readouterr().out


def test_live_check_writes_a_file_when_every_answer_is_live(monkeypatch, tmp_path):
    from tests.test_plan import GOOD
    data = expected()

    class Good:
        name = "watsonx"
        text_model_id = "vendor/text"

        def explain(self, names, retry=False):
            return {"source": "live", "results": {
                n: {"id": data[n], "x": "" if data[n] == "NONE" else "Can change sweating in heat."}
                for n in names}}

        def plan(self, context, retry=False):
            return {"source": "live", **GOOD}

    monkeypatch.setattr(live_check_m2, "get_provider", lambda: Good())
    monkeypatch.setattr(live_check_m2, "ROOT", tmp_path)
    monkeypatch.setattr(live_check_m2, "load_env_file", lambda: [])
    (tmp_path / "eval" / "results").mkdir(parents=True)
    (tmp_path / "eval" / "explain_expected.json").write_text(json.dumps({"expected": data}), encoding="utf-8")
    assert live_check_m2.main(["--run"]) == 0
    files = list((tmp_path / "eval" / "results").iterdir())
    assert len(files) == 1 and "_m2_vendor__text" in files[0].name
    report = json.loads(files[0].read_text(encoding="utf-8"))
    assert report["calls_made"] == 3
    assert report["E4_class_accuracy"]["correct"] == 20
    assert all(report["scenario_matches_expected"].values())
