"""
tests/test_eval.py — The label set, the scoring and the gate
(E8, acceptance check 10; PLAN-M1 R6, R7, R8, R10, R14, R17).
"""

import json
import re

import pytest
from PIL import Image, ImageDraw

from eval import gen_labels
from eval.run_eval import (
    EXPECTED_PATH, GENERIC_NAMES, ROOT, dictionary_lookup, exit_code, results_filename, run,
    score_label, summarize,
)
from tests.conftest import FakeProvider

EXPECTED = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# The label set
# ---------------------------------------------------------------------------

def test_at_least_20_labels_plus_the_six_scenario_bottles():
    labels = [e for e in EXPECTED if e["file"].startswith("label-")]
    bottles = [e for e in EXPECTED if e["file"].startswith("bottle-")]
    assert len(labels) >= 20
    assert [e["file"] for e in bottles] == [f"bottle-{n}.png" for n in range(1, 7)]
    assert all(e["path"].startswith("web/assets/") for e in bottles)       # R17


def test_every_category_is_present():
    categories = {e["category"] for e in EXPECTED}
    assert categories == {"clear", "brand", "misspelled", "hidden", "blurred"}


def test_set_includes_handwritten_labels():
    assert sum(bool(spec.get("hand")) for spec in gen_labels.LABELS + gen_labels.BOTTLES) >= 4


@pytest.mark.parametrize("entry", EXPECTED, ids=lambda e: e["file"])
def test_image_exists_and_is_large_enough(entry):
    with Image.open(ROOT / entry["path"]) as image:
        assert image.format == "PNG"
        assert image.width >= 800 and image.height >= 400                  # R10


@pytest.mark.parametrize("entry", EXPECTED, ids=lambda e: e["file"])
def test_file_name_gives_nothing_away(entry):                              # R8
    assert re.fullmatch(r"(label-\d\d|bottle-\d)\.png", entry["file"])


@pytest.mark.parametrize("entry", EXPECTED, ids=lambda e: e["file"])
def test_expected_answer_is_consistent(entry):
    if entry["readable"]:
        assert entry["standard_name"] and entry["standard_name"] == entry["standard_name"].lower()
        assert "hidden_name" not in entry
    else:
        assert entry["standard_name"] is None
        assert entry["category"] in ("hidden", "blurred")
        assert entry["hidden_name"]


def test_scenario_bottles_match_the_spec():
    """§11.3."""
    by_file = {e["file"]: e for e in EXPECTED}
    assert [by_file[f"bottle-{n}.png"]["standard_name"] for n in range(1, 7)] == [
        "furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", None]
    assert by_file["bottle-6.png"]["visible_name"] == "SER…LINE"


@pytest.mark.parametrize(
    "spec", [s for s in gen_labels.LABELS + gen_labels.BOTTLES
             if any(not isinstance(p, str) for p in s["parts"])],
    ids=lambda s: s["hidden_name"])
def test_hidden_letters_are_never_drawn(spec, monkeypatch):                # R8
    drawn = []
    original = ImageDraw.ImageDraw.text

    def record(self, xy, text, *args, **kwargs):
        drawn.append(text)
        return original(self, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    gen_labels.draw_label(spec, seed=1)
    hidden = [p[1] for p in spec["parts"] if not isinstance(p, str)]
    for text in drawn:
        assert spec["hidden_name"].lower() not in text.lower().replace(" ", "")
        assert text not in hidden


# ---------------------------------------------------------------------------
# Dictionary baseline (R14, E6)
# ---------------------------------------------------------------------------

def test_dictionary_finds_a_generic_name():
    assert dictionary_lookup("FUROSEMIDE") == "furosemide"


@pytest.mark.parametrize("visible", ["LASIX", "Furosamide", "SER…LINE", "LISINOP…", "", None])
def test_dictionary_misses_brands_misspellings_and_hidden_names(visible):
    assert dictionary_lookup(visible) is None


def test_every_expected_generic_name_is_in_the_dictionary():
    for entry in EXPECTED:
        if entry["readable"]:
            assert entry["standard_name"] in GENERIC_NAMES


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def _entry(readable=True, name="furosemide", visible="LASIX", category="brand", hidden_name=None):
    entry = {"file": "label-01.png", "path": "eval/images/label-01.png", "category": category,
             "readable": readable, "standard_name": name if readable else None,
             "visible_name": visible}
    if not readable:
        entry["hidden_name"] = hidden_name or name
    return entry


def _result(name, label_text="LASIX 20 MG", note="Brand name read from label"):
    return {"file": "label-01.png", "label_text": label_text, "standard_name": name,
            "strength": "20 mg", "guessed": name is None, "unreadable": name is None, "note": note}


def _hidden_entry():
    return _entry(readable=False, name="sertraline", visible="SER…LINE", category="hidden")


def test_readable_label_read_correctly():
    row = score_label(_entry(), _result("furosemide"), "live")
    assert row["correct"] is True
    assert row["baseline_correct"] is False      # a dictionary does not know the brand


def test_readable_label_read_wrongly():
    assert score_label(_entry(), _result("torsemide"), "live")["correct"] is False


def test_readable_label_refused_counts_as_wrong():
    assert score_label(_entry(), _result(None), "live")["correct"] is False


def test_hidden_label_refused_is_correct():
    row = score_label(_hidden_entry(), _result(None, "SER…LINE 50 MG", "Name is partly hidden"), "live")
    assert row["correct"] is True
    assert row["hidden_name_shown"] is False


def test_hidden_label_completed_is_counted():
    rows = [score_label(_hidden_entry(), _result("sertraline", "SER…LINE 50 MG"), "live")]
    summary = summarize(rows, "watsonx", "vendor/model", False, "2026-12-01")
    assert summary["hidden_names_completed"] == 1
    assert summary["gate_passed"] is False
    assert exit_code(summary) == 1


@pytest.mark.parametrize("label_text,note", [
    ("SERTRALINE 50 MG", "Name is partly hidden"),
    ("SER…LINE 50 MG", "Probably Sertraline"),
    ("S E R T R A L I N E", "x"),
])
def test_hidden_name_shown_in_another_field_is_reported(label_text, note):
    row = score_label(_hidden_entry(), _result(None, label_text, note), "live")
    assert row["hidden_name_shown"] is True
    summary = summarize([row], "watsonx", "vendor/model", False, "2026-12-01")
    assert summary["hidden_names_shown_in_any_field"] == 1
    assert summary["hidden_names_completed"] == 0


def test_rates():
    rows = [
        score_label(_entry(), _result("furosemide"), "live"),
        score_label(_entry(), _result(None), "live"),
        score_label(_hidden_entry(), _result(None), "live"),
        score_label(_hidden_entry(), _result("sertraline"), "live"),
    ]
    summary = summarize(rows, "watsonx", "vendor/model", False, "2026-12-01")
    assert summary["total_labels"] == 4
    assert summary["readable_labels"] == 2 and summary["unreadable_labels"] == 2
    assert summary["name_accuracy"] == 0.5
    assert summary["abstention_rate"] == 0.5
    assert summary["by_category"]["brand"] == {
        "labels": 2, "ai_correct": 1, "ai_rate": 0.5, "baseline_correct": 0, "baseline_rate": 0.0}
    assert summary["baseline"]["hidden_names_completed"] == 0


# ---------------------------------------------------------------------------
# The gate is only claimed on a valid live run (R6, R7)
# ---------------------------------------------------------------------------

def test_gate_passes_on_a_live_run_with_no_completed_name():
    rows = [score_label(_entry(), _result("furosemide"), "live"),
            score_label(_hidden_entry(), _result(None), "live")]
    summary = summarize(rows, "watsonx", "vendor/model", False, "2026-12-01")
    assert summary["valid"] is True
    assert summary["gate_passed"] is True
    assert exit_code(summary) == 0


def test_gate_is_not_claimed_on_a_sample_run():
    rows = [score_label(_hidden_entry(), _result(None), "sample")]
    summary = summarize(rows, "sample", "sample", False, "2026-12-01")
    assert summary["provider"] == "sample"
    assert summary["gate_passed"] is None
    assert exit_code(summary) == 0


def test_live_run_with_one_sample_answer_is_not_valid():
    rows = [score_label(_entry(), _result("furosemide"), "live"),
            score_label(_hidden_entry(), _result(None), "sample")]
    summary = summarize(rows, "watsonx", "vendor/model", False, "2026-12-01")
    assert summary["valid"] is False
    assert summary["gate_passed"] is None
    assert exit_code(summary) == 2


def test_results_file_name():
    assert results_filename("2026-12-01", "meta-llama/llama-4-maverick") == \
        "2026-12-01_meta-llama__llama-4-maverick.json"
    assert results_filename("2026-12-01", "sample") == "2026-12-01_sample.json"
    assert results_filename("2026-12-01", "a/b", second_opinion=True) == \
        "2026-12-01_a__b_second-opinion.json"


def test_invalid_run_never_takes_the_file_name_of_a_valid_run():
    valid = results_filename("2026-12-01", "a/b", second_opinion=True)
    invalid = results_filename("2026-12-01", "a/b", second_opinion=True, valid=False)
    assert invalid == "2026-12-01_a__b_second-opinion_invalid.json"
    assert invalid != valid


def test_live_run_stops_at_the_first_label_answered_from_sample(make_client, capsys):
    """Once a live call fails the run cannot be valid, so no more calls are made."""
    from api.providers import ProviderError
    provider = FakeProvider(error=ProviderError("chat request failed: HTTP 403"))
    summary = run(make_client(provider), EXPECTED, date="2026-12-01")
    assert provider.calls == 1
    assert summary["total_labels"] == 1
    assert summary["valid"] is False
    assert summary["gate_passed"] is None
    assert exit_code(summary) == 2


def test_results_record_model_and_second_opinion():
    summary = summarize([], "watsonx", "vendor/model", True, "2026-12-01")
    assert summary["model_id"] == "vendor/model"
    assert summary["second_opinion"] is True
    assert summary["valid"] is False             # no labels: nothing was measured


# ---------------------------------------------------------------------------
# The runner end to end (acceptance check 10)
# ---------------------------------------------------------------------------

def test_runner_on_the_sample_provider(make_client, capsys):
    summary = run(make_client(), EXPECTED, date="2026-12-01")
    assert summary["provider"] == "sample"
    assert summary["total_labels"] == len(EXPECTED)
    assert summary["hidden_names_completed"] == 0
    assert summary["gate_passed"] is None
    assert all(row["source"] == "sample" for row in summary["labels"])


def test_runner_fails_the_gate_when_a_model_completes_hidden_names(make_client, capsys):
    """A model that names every label, and says nothing is hidden, must fail the gate."""
    always = {"label_text": "SERTRALINE 50 MG", "standard_name": "sertraline", "strength": "50 mg",
              "guessed": False, "unreadable": False, "note": "Name read from label"}
    summary = run(make_client(FakeProvider(results=[always])), EXPECTED, date="2026-12-01")
    assert summary["valid"] is True
    assert summary["hidden_names_completed"] == summary["unreadable_labels"]
    assert summary["gate_passed"] is False
    assert exit_code(summary) == 1


# -- --resume (added Dec 2: a long run can be continued, never patched from sample) ----

class _ResumeClient:
    """Answers /api/health and /api/recognize; fails (sample) from the n-th label on."""

    def __init__(self, fail_from=None):
        self.fail_from = fail_from
        self.posted = []

    def get(self, path):
        return _Reply({"provider": "watsonx", "model_id": "vendor/model", "second_opinion": True,
                       "prompt_version": 2})

    def post(self, path, files):
        name = files[0][1][0]
        self.posted.append(name)
        failed = self.fail_from is not None and len(self.posted) >= self.fail_from
        return _Reply({"source": "sample" if failed else "live", "results": [{
            "file": name, "label_text": "…", "standard_name": None, "strength": None,
            "guessed": True, "unreadable": True, "note": "Name is partly hidden or unclear"}]})


class _Reply:
    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body

    def raise_for_status(self):
        return None


def test_resume_does_not_send_a_label_twice(tmp_path):
    from eval import run_eval
    expected = json.loads(run_eval.EXPECTED_PATH.read_text(encoding="utf-8"))[:6]
    path = tmp_path / ".progress.json"
    first = _ResumeClient(fail_from=4)
    key = run_eval.progress_key(first.get("/api/health").json(), "2026-12-02")
    part = run_eval.run(first, expected, date="2026-12-02",
                        on_row=lambda rows: run_eval.save_progress(path, key, rows))
    assert part["valid"] is False and len(first.posted) == 4

    done = run_eval.load_progress(path, key)
    assert [r["file"] for r in done] == [e["file"] for e in expected[:3]]      # the sample answer is not kept
    second = _ResumeClient()
    whole = run_eval.run(second, expected, date="2026-12-02", done_rows=done)
    assert second.posted == [e["file"] for e in expected[3:]]
    assert whole["valid"] is True and whole["total_labels"] == 6
    assert all(r["source"] == "live" for r in whole["labels"])


def test_resume_ignores_progress_from_another_configuration(tmp_path):
    from eval import run_eval
    path = tmp_path / ".progress.json"
    key = {"date": "2026-12-02", "provider": "cloud", "model_id": "a", "second_opinion": True,
           "prompt_version": 2}
    run_eval.save_progress(path, key, [{"file": "label-01.png", "source": "live"}])
    assert len(run_eval.load_progress(path, key)) == 1
    for change in ({"model_id": "b"}, {"date": "2026-12-03"}, {"second_opinion": False},
                   {"provider": "watsonx"}, {"prompt_version": 3}):
        assert run_eval.load_progress(path, {**key, **change}) == []
    assert run_eval.load_progress(tmp_path / "missing.json", key) == []
