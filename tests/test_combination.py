"""
tests/test_combination.py — Combination rule tests (§9.2).

6 tests.
"""

import pytest
from rules.combination import apply_combination_rule


def _med(standard_name, library_id, tier):
    return {"standard_name": standard_name, "library_id": library_id, "tier": tier}


def test_diuretic_and_ace_raises_to_A():
    """furosemide (DIU) + lisinopril (ACE) → lisinopril raised to tier A, tagged CDC-COMBO"""
    meds = [
        _med("furosemide", "CDC-DIU", "A"),
        _med("lisinopril", "CDC-ACE", "B"),
    ]
    result = apply_combination_rule(meds)
    ace = next(m for m in result if m["standard_name"] == "lisinopril")
    assert ace["tier"] == "A"
    assert ace.get("tag") == "CDC-COMBO"
    # DIU itself is unchanged
    diu = next(m for m in result if m["standard_name"] == "furosemide")
    assert diu["tier"] == "A"
    assert "tag" not in diu


def test_diuretic_and_arb_raises_to_A():
    """furosemide (DIU) + losartan (ARB) → losartan raised to tier A, tagged CDC-COMBO"""
    meds = [
        _med("furosemide", "CDC-DIU", "A"),
        _med("losartan", "CDC-ARB", "B"),
    ]
    result = apply_combination_rule(meds)
    arb = next(m for m in result if m["standard_name"] == "losartan")
    assert arb["tier"] == "A"
    assert arb.get("tag") == "CDC-COMBO"


def test_diuretic_alone_stays_A():
    """furosemide alone → tier A, no CDC-COMBO tag"""
    meds = [_med("furosemide", "CDC-DIU", "A")]
    result = apply_combination_rule(meds)
    assert result[0]["tier"] == "A"
    assert "tag" not in result[0]


def test_ace_alone_stays_B():
    """lisinopril alone → tier B, no change"""
    meds = [_med("lisinopril", "CDC-ACE", "B")]
    result = apply_combination_rule(meds)
    assert result[0]["tier"] == "B"
    assert "tag" not in result[0]


def test_arb_alone_stays_B():
    """losartan alone → tier B, no change"""
    meds = [_med("losartan", "CDC-ARB", "B")]
    result = apply_combination_rule(meds)
    assert result[0]["tier"] == "B"
    assert "tag" not in result[0]


def test_no_combination_no_change():
    """quetiapine + metformin → neither raised"""
    meds = [
        _med("quetiapine", "CDC-APS", "A"),
        _med("metformin", "NONE", "not_listed"),
    ]
    result = apply_combination_rule(meds)
    assert result[0]["tier"] == "A"
    assert result[1]["tier"] == "not_listed"
    assert "tag" not in result[0]
    assert "tag" not in result[1]


def test_does_not_mutate_input():
    """apply_combination_rule must not mutate its input"""
    meds = [
        _med("furosemide", "CDC-DIU", "A"),
        _med("lisinopril", "CDC-ACE", "B"),
    ]
    original_tier = meds[1]["tier"]
    apply_combination_rule(meds)
    assert meds[1]["tier"] == original_tier
