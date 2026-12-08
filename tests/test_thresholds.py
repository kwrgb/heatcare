"""
tests/test_thresholds.py — Alert threshold tests (§10.1).

11 tests.
"""

import pytest
from rules.thresholds import alert_level, checkin_required


# ---------------------------------------------------------------------------
# Alert level
# ---------------------------------------------------------------------------

def test_heatrisk_3_always_alerts():
    assert alert_level(3) == "alert"


def test_heatrisk_4_always_alerts():
    assert alert_level(4) == "alert"


def test_heatrisk_2_tier_a_medicine_alerts():
    assert alert_level(2, tier_a_present=True) == "alert"


def test_heatrisk_2_no_ac_alerts():
    assert alert_level(2, working_ac=False) == "alert"


def test_heatrisk_2_lives_alone_alerts():
    assert alert_level(2, lives_alone=True) == "alert"


def test_heatrisk_2_no_conditions_app_only():
    assert alert_level(2, tier_a_present=False, working_ac=True, lives_alone=False) == "app_only"


def test_heatrisk_1_no_alert():
    assert alert_level(1) == "none"


def test_heatrisk_0_no_alert():
    assert alert_level(0) == "none"


# ---------------------------------------------------------------------------
# Check-in required
# ---------------------------------------------------------------------------

def test_checkin_runs_at_heatrisk_3():
    assert checkin_required(3) is True


def test_checkin_runs_at_heatrisk_4():
    assert checkin_required(4) is True


def test_checkin_not_sent_at_heatrisk_2():
    assert checkin_required(2) is False
