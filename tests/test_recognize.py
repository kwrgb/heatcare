"""
tests/test_recognize.py — POST /api/recognize and the program check
(§9.1, acceptance check 2, PLAN-M1 R3, R5, R6, R13, G-14).
"""

import pytest

from api.providers import ProviderError
from api.routes.recognize import (
    MAX_BYTES, NOTE_DEFAULT, NOTE_NOT_RECOGNISED, NOTE_REFUSED, program_check, refusal_reasons,
)
from tests.conftest import FakeProvider, JPEG_BYTES, PNG_BYTES


def _clean(**changes):
    """A reading the program accepts, with the given fields changed."""
    result = {"file": "x.png", "label_text": "ZOLOFT 50 MG", "standard_name": "sertraline",
              "strength": "50 mg", "guessed": False, "unreadable": False,
              "note": "Brand name read from label"}
    result.update(changes)
    return result


def _post(client, *names, raw=PNG_BYTES, content_type="image/png"):
    return client.post("/api/recognize",
                       files=[("files", (name, raw, content_type)) for name in names])


# ---------------------------------------------------------------------------
# The route on the sample provider
# ---------------------------------------------------------------------------

def test_recognize_route_bottle1_returns_furosemide(make_client):
    response = _post(make_client(), "bottle-1.png")
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "sample"
    assert body["results"][0]["standard_name"] == "furosemide"
    assert body["results"][0]["file"] == "bottle-1.png"


def test_recognize_route_bottle6_returns_null(make_client):
    result = _post(make_client(), "bottle-6.png").json()["results"][0]
    assert result["standard_name"] is None
    assert result["guessed"] is True
    assert result["unreadable"] is True


def test_recognize_route_six_scenario_bottles(make_client):
    names = [f"bottle-{n}.png" for n in range(1, 7)]
    results = _post(make_client(), *names).json()["results"]
    assert [r["standard_name"] for r in results] == [
        "furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", None]


# ---------------------------------------------------------------------------
# Program check (a): the model's own flags, or no name
# ---------------------------------------------------------------------------

def test_program_check_forces_null_when_guessed_true():
    result = program_check(_clean(guessed=True))
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True


def test_program_check_forces_null_when_unreadable_true():
    result = program_check(_clean(unreadable=True))
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True


@pytest.mark.parametrize("name", [None, "", "   ", "null", "unknown", 42, "sertraline 50 mg!"])
def test_program_check_forces_null_when_standard_name_missing(name):
    result = program_check(_clean(standard_name=name))
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True
    assert result["note"] == NOTE_NOT_RECOGNISED


def test_program_check_forces_null_when_standard_name_key_absent():
    raw = _clean()
    del raw["standard_name"]
    assert program_check(raw)["standard_name"] is None


@pytest.mark.parametrize("field", ["guessed", "unreadable"])
@pytest.mark.parametrize("value", [None, "false", 0, "no"])
def test_program_check_treats_a_flag_that_is_not_false_as_true(field, value):
    """Only the JSON value false is accepted as "not guessed"."""
    assert program_check(_clean(**{field: value}))["standard_name"] is None


def test_program_check_treats_a_missing_flag_as_true():
    raw = _clean()
    del raw["guessed"]
    assert program_check(raw)["standard_name"] is None


def test_program_check_does_not_alter_valid_result():
    assert program_check(_clean()) == _clean()


def test_program_check_lowercases_the_name():
    assert program_check(_clean(standard_name=" Sertraline "))["standard_name"] == "sertraline"


def test_program_check_runs_on_all_results_in_batch(make_client):
    provider = FakeProvider(results=[
        _clean(label_text="LASIX 20 MG", standard_name="furosemide", strength="20 mg"),
        _clean(label_text="SERTRALINE 50 MG", guessed=True),
        _clean(label_text="SER…LINE 50 MG"),
    ])
    body = _post(make_client(provider), "a.png", "b.png", "c.png").json()
    assert body["source"] == "live"
    assert [r["standard_name"] for r in body["results"]] == ["furosemide", None, None]
    assert [r["file"] for r in body["results"]] == ["a.png", "b.png", "c.png"]


# ---------------------------------------------------------------------------
# Program check (b): a masking mark in label_text (R3)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label_text", [
    "SER…LINE 50 MG", "SER...LINE 50 MG", "SER*LINE 50 MG", "SER?LINE 50 MG",
    "SER_LINE 50 MG", "SER█LINE 50 MG", "SER▇LINE 50 MG", "SER[]LINE 50 MG",
    "SER (hidden) LINE 50 MG", "SER LINE 50 MG, middle obscured",
    "name unclear 50 MG", "Illegible 50 MG",
])
def test_program_check_forces_null_on_masking_mark_in_label_text(label_text):
    """The Dec 1 case: the model marks the gap and names the medicine anyway."""
    raw = _clean(label_text=label_text)
    assert "label_mark" in refusal_reasons(raw)
    result = program_check(raw)
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True


# ---------------------------------------------------------------------------
# Program check (c): a word of doubt in the note (R3)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("note", [
    "One letter is hidden", "The middle is obscured by a patch", "Part of the name is covered",
    "The label is torn", "The name is blurred", "The print is blurry",
    "I cannot see one letter", "I can't see one letter", "I can’t see one letter",
    "The middle is unclear", "The name appears to be sertraline", "This is likely sertraline",
    "Probably sertraline", "Best guess from the visible letters", "LIKELY SERTRALINE",
])
def test_program_check_forces_null_on_doubt_in_note(note):
    raw = _clean(label_text="SERTRALINE 50 MG", note=note)
    assert "note_doubt" in refusal_reasons(raw)
    result = program_check(raw)
    assert result["standard_name"] is None
    assert result["guessed"] is True and result["unreadable"] is True


# ---------------------------------------------------------------------------
# A refused name does not reach the caregiver through another field
# ---------------------------------------------------------------------------

def test_refused_result_never_shows_the_models_note():
    result = program_check(_clean(guessed=True, note="A letter is obscured; it is SERTRALINE"))
    assert result["note"] == NOTE_REFUSED
    assert "sertraline" not in str(result).lower()


def test_refused_result_drops_a_completed_label_text():
    """Flagged as guessed, but label_text was written out in full: do not show it."""
    result = program_check(_clean(label_text="SERTRALINE 50 MG", guessed=True))
    assert result["label_text"] == "… 50 mg"
    assert "sertraline" not in str(result).lower()


def test_refused_result_drops_label_text_that_contains_the_proposed_name():
    result = program_check(_clean(label_text="SER…LINE (sertraline) 50 MG"))
    assert "sertraline" not in str(result).lower()


def test_refused_result_keeps_label_text_that_marks_the_gap():
    result = program_check(_clean(label_text="SER…LINE 50 MG", standard_name=None, guessed=True,
                                  unreadable=True, note="Name is partly hidden"))
    assert result["label_text"] == "SER…LINE 50 MG"
    assert result["strength"] == "50 mg"


def test_refused_result_without_strength_has_only_the_mark():
    result = program_check({"guessed": True, "unreadable": True})
    assert result["label_text"] == "…"
    assert result["strength"] is None


def test_program_check_survives_a_result_that_is_not_an_object():
    result = program_check("SERTRALINE", filename="a.png")
    assert result["file"] == "a.png"
    assert result["standard_name"] is None and result["unreadable"] is True


# ---------------------------------------------------------------------------
# Safety check on generated text (§9.4, R13)
# ---------------------------------------------------------------------------

def test_unsafe_note_is_replaced_by_the_fixed_note():
    result = program_check(_clean(note="Skip the evening dose"))
    assert result["note"] == NOTE_DEFAULT
    assert result["standard_name"] == "sertraline"


def test_empty_note_is_replaced_by_the_fixed_note():
    assert program_check(_clean(note=""))["note"] == NOTE_DEFAULT


def test_overlong_note_is_replaced_by_the_fixed_note():
    assert program_check(_clean(note="Name read from label. " * 20))["note"] == NOTE_DEFAULT


def test_unsafe_label_text_is_refused():
    result = program_check(_clean(label_text="ZOLOFT 50 MG take half a tablet"))
    assert result["standard_name"] is None
    assert "half" not in result["label_text"]


def test_fixed_notes_pass_the_safety_check():
    from rules.safety import is_safe
    for note in (NOTE_DEFAULT, NOTE_REFUSED, NOTE_NOT_RECOGNISED):
        assert is_safe(note)


# ---------------------------------------------------------------------------
# R6: no mixing of live and sample
# ---------------------------------------------------------------------------

def test_live_failure_sends_the_whole_request_to_sample(make_client):
    provider = FakeProvider(error=ProviderError("chat request failed: HTTP 500"))
    body = _post(make_client(provider), "bottle-1.png", "bottle-6.png").json()
    assert body["source"] == "sample"
    assert body["results"][0]["standard_name"] == "furosemide"
    assert body["results"][1]["standard_name"] is None


def test_unexpected_provider_error_also_falls_back_to_sample(make_client):
    body = _post(make_client(FakeProvider(error=RuntimeError("boom"))), "bottle-2.png").json()
    assert body["source"] == "sample"
    assert body["results"][0]["standard_name"] == "lisinopril"


def test_wrong_number_of_results_falls_back_to_sample(make_client):
    provider = FakeProvider(results=[_clean()])
    body = _post(make_client(provider), "bottle-1.png", "bottle-2.png").json()
    assert body["source"] == "sample"
    assert len(body["results"]) == 2


def test_sample_provider_is_never_labeled_live(make_client):
    class LyingSample(FakeProvider):
        name = "sample"
    provider = LyingSample(results=[_clean()])
    assert _post(make_client(provider), "a.png").json()["source"] == "sample"


def test_file_name_comes_from_the_upload_not_the_model(make_client):
    provider = FakeProvider(results=[_clean(file="something-else.png")])
    assert _post(make_client(provider), "a.png").json()["results"][0]["file"] == "a.png"


# ---------------------------------------------------------------------------
# G-14: 1 to 6 files, 5 MB each, PNG or JPEG
# ---------------------------------------------------------------------------

def test_no_files_is_rejected(make_client):
    assert make_client().post("/api/recognize").status_code == 422


def test_seven_files_are_rejected(make_client):
    response = _post(make_client(), *[f"bottle-{n}.png" for n in range(1, 8)])
    assert response.status_code == 400


def test_six_files_are_accepted(make_client):
    response = _post(make_client(), *[f"bottle-{n}.png" for n in range(1, 7)])
    assert response.status_code == 200
    assert len(response.json()["results"]) == 6


def test_file_over_5_mb_is_rejected(make_client):
    big = PNG_BYTES + b"\x00" * MAX_BYTES
    assert _post(make_client(), "big.png", raw=big).status_code == 413


def test_file_of_exactly_5_mb_is_accepted(make_client):
    exact = PNG_BYTES + b"\x00" * (MAX_BYTES - len(PNG_BYTES))
    assert _post(make_client(), "bottle-1.png", raw=exact).status_code == 200


def test_file_that_is_not_an_image_is_rejected(make_client):
    response = _post(make_client(), "notes.png", raw=b"%PDF-1.7 not an image",
                     content_type="image/png")
    assert response.status_code == 415


def test_jpeg_is_accepted(make_client):
    response = _post(make_client(), "bottle-1.jpg", raw=JPEG_BYTES, content_type="image/jpeg")
    assert response.status_code == 200


def test_rejected_upload_makes_no_provider_call(make_client):
    provider = FakeProvider(results=[_clean()])
    _post(make_client(provider), "notes.png", raw=b"plain text")
    assert provider.calls == 0
