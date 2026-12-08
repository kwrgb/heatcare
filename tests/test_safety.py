"""
tests/test_safety.py — Safety check tests (§9.4).

25 tests: 24 phrase/limit checks + 1 guidance URL check.
"""

import json
import os
import pytest
from rules.safety import is_safe


# ---------------------------------------------------------------------------
# Always-banned phrases
# ---------------------------------------------------------------------------

def test_ban_stop_taking():
    assert is_safe("Please stop taking this medicine") is False


def test_ban_skip_whole_word():
    assert is_safe("You can skip this dose today") is False


def test_ban_skip_not_triggered_in_skippy():
    # "skippy" contains "skip" but is not the whole word
    assert is_safe("She likes Skippy peanut butter") is True


def test_ban_take_less():
    assert is_safe("Try to take less of it") is False


def test_ban_lower_the_dose():
    assert is_safe("The doctor said lower the dose") is False


def test_ban_switch_to():
    assert is_safe("Consider switch to a different pill") is False


def test_ban_double_whole_word():
    assert is_safe("Do not double the amount") is False


def test_ban_half_dose():
    assert is_safe("Take half dose in the morning") is False


def test_ban_half_a_dose():
    assert is_safe("Take half a dose today") is False


def test_ban_half_tablet():
    assert is_safe("Break it into half tablet") is False


def test_ban_half_a_tablet():
    assert is_safe("Take half a tablet with water") is False


def test_ban_half_pill():
    assert is_safe("She takes half pill at night") is False


def test_ban_half_a_pill():
    assert is_safe("She should take half a pill") is False


# ---------------------------------------------------------------------------
# Fluid-limit phrases (banned only when has_fluid_limit=True)
# ---------------------------------------------------------------------------

def test_fluid_ban_drink_more():
    assert is_safe("She should drink more water", has_fluid_limit=True) is False


def test_fluid_ban_extra_water():
    assert is_safe("Have some extra water today", has_fluid_limit=True) is False


def test_fluid_ban_stay_hydrated():
    assert is_safe("Remember to stay hydrated", has_fluid_limit=True) is False


def test_fluid_ban_plenty_of_water():
    assert is_safe("Drink plenty of water", has_fluid_limit=True) is False


def test_fluid_ban_plenty_of_fluids():
    assert is_safe("Make sure she gets plenty of fluids", has_fluid_limit=True) is False


def test_fluid_ban_more_fluids():
    assert is_safe("She needs more fluids today", has_fluid_limit=True) is False


def test_fluid_phrases_allowed_without_limit():
    # Fluid phrases pass when no fluid limit is set
    assert is_safe("She should drink more water", has_fluid_limit=False) is True
    assert is_safe("Remember to stay hydrated", has_fluid_limit=False) is True


# ---------------------------------------------------------------------------
# Length limit
# ---------------------------------------------------------------------------

def test_220_char_limit():
    # Exactly 220 characters is rejected
    text = "a" * 220
    assert is_safe(text) is False


def test_219_char_allowed():
    # 219 characters is accepted
    text = "a" * 219
    assert is_safe(text) is True


# ---------------------------------------------------------------------------
# Empty string
# ---------------------------------------------------------------------------

def test_empty_string_rejected():
    assert is_safe("") is False


# ---------------------------------------------------------------------------
# Case-insensitive
# ---------------------------------------------------------------------------

def test_case_insensitive():
    assert is_safe("STOP TAKING the medicine") is False


# ---------------------------------------------------------------------------
# Guidance library URL check (from person review B7)
# ---------------------------------------------------------------------------

def test_guidance_urls_are_the_cdc_page():
    expected_url = (
        "https://www.cdc.gov/heat-health/hcp/clinical-guidance/"
        "heat-and-medications-guidance-for-clinicians.html"
    )
    here = os.path.dirname(__file__)
    guidance_path = os.path.join(here, "..", "library", "guidance.json")
    with open(guidance_path) as f:
        entries = json.load(f)
    for entry in entries:
        assert entry["cdc_url"] == expected_url, (
            f"Entry {entry['id']} has unexpected URL: {entry['cdc_url']}"
        )
