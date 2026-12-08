"""
tests/test_provider_sample.py — The sample provider (§9.5, §11.3).
"""

import pytest

from api.providers.sample import SampleProvider


def _one(filename):
    out = SampleProvider().recognize([(filename, b"")])
    return out["results"][0]


def test_sample_recognize_known_bottle_1():
    result = _one("bottle-1.png")
    assert result["label_text"] == "LASIX 20 MG"
    assert result["standard_name"] == "furosemide"
    assert result["strength"] == "20 mg"


def test_sample_recognize_known_bottle_2():
    assert _one("bottle-2.png")["standard_name"] == "lisinopril"


def test_sample_recognize_known_bottle_3():
    result = _one("bottle-3.png")
    assert result["label_text"] == "Quetiapin 25mg"
    assert result["standard_name"] == "quetiapine"


def test_sample_recognize_known_bottle_4():
    assert _one("bottle-4.png")["standard_name"] == "metformin"


def test_sample_recognize_known_bottle_5():
    assert _one("bottle-5.png")["standard_name"] == "atorvastatin"


def test_sample_recognize_bottle_6_is_unreadable():
    result = _one("bottle-6.png")
    assert result["standard_name"] is None
    assert result["guessed"] is True
    assert result["unreadable"] is True
    assert "sertraline" not in str(result).lower()


def test_sample_source_is_sample():
    out = SampleProvider().recognize([("bottle-1.png", b""), ("other.png", b"")])
    assert out["source"] == "sample"
    assert SampleProvider().name == "sample"


def test_sample_unknown_file_returns_unreadable():
    result = _one("holiday-photo.png")
    assert result["standard_name"] is None
    assert result["guessed"] is True
    assert result["unreadable"] is True


@pytest.mark.parametrize("number", range(1, 21))
def test_sample_never_reads_an_evaluation_label(number):
    """R8: the sample provider gives the generic unreadable result for every evaluation label."""
    result = _one(f"label-{number:02d}.png")
    assert result["standard_name"] is None
    assert result["unreadable"] is True


def test_sample_results_have_the_spec_shape_and_order():
    files = [(f"bottle-{n}.png", b"") for n in range(1, 7)]
    results = SampleProvider().recognize(files)["results"]
    assert [r["file"] for r in results] == [name for name, _ in files]
    for result in results:
        assert set(result) == {
            "file", "label_text", "standard_name", "strength", "guessed", "unreadable", "note"}
