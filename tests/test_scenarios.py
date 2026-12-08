"""
tests/test_scenarios.py — Six integration scenario traces.

Each trace creates an episode, feeds a sequence of events to step(), and
asserts the final state and key actions at each step.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from conftest import make_episode, make_event
from escalation.engine import step


def action_names(actions):
    return [a["name"] for a in actions]


# ---------------------------------------------------------------------------
# Scenario 1: Rosa default path
# Rosa replies 2 → Dana asks Elena → Elena presses 1 → callback Elena presses 1
# Rows exercised: 1, 3, 12, 15, 19
# ---------------------------------------------------------------------------

def test_scenario_rosa_default_path():
    """Rosa replies 2 → Dana asks Elena → Elena 1 → callback 1 → CONFIRMED by local."""
    ep = make_episode(
        person_id="rosa",
        state="SCHEDULED",
        has_primary=True,
        has_local_contact=True,
        elder_contacts_today=0,
    )

    # Row 1: check-in due at 10:00
    ev1 = make_event("checkin_due", event_id="e1", time="2026-07-09T10:00:00")
    ep, acts = step(ep, ev1)
    assert ep["state"] == "AWAITING_ELDER", f"After row 1: {ep['state']}"
    assert "send_checkin" in action_names(acts)

    # Row 3: Rosa replies 2 (AC not working, has primary)
    ev2 = make_event("elder_reply", payload={"reply": "2"}, event_id="e2",
                     time="2026-07-09T10:07:00")
    ep, acts = step(ep, ev2)
    assert ep["state"] == "PRIMARY_ALERTED", f"After row 3: {ep['state']}"
    assert ep["reason"] == "ac"
    assert "auto_reply_211" in action_names(acts)
    assert "urgent_alert_primary" in action_names(acts)

    # Row 12: Dana taps "Ask Elena to check on her"
    ev3 = make_event("primary_tap_ask", event_id="e3", time="2026-07-09T10:08:00")
    ep, acts = step(ep, ev3)
    assert ep["state"] == "BACKUP_CALLING", f"After row 12: {ep['state']}"
    assert "call_local_contact_ask" in action_names(acts)

    # Row 15: Elena presses 1 (can go now)
    ev4 = make_event("local_key", payload={"key": "1"}, event_id="e4",
                     time="2026-07-09T10:09:00")
    ep, acts = step(ep, ev4)
    assert ep["state"] == "BACKUP_CHECKING", f"After row 15: {ep['state']}"
    assert "play_thankyou" in action_names(acts)
    assert "schedule_callback" in action_names(acts)

    # Row 19: callback — Elena presses 1 (saw her, she's OK)
    ev5 = make_event("callback_key", payload={"key": "1"}, event_id="e5",
                     time="2026-07-09T10:29:00")
    ep, acts = step(ep, ev5)
    assert ep["state"] == "CONFIRMED", f"After row 19: {ep['state']}"
    assert ep["closed_by"] == "local_contact"
    assert "tell_primary_saw_ok" in action_names(acts)


# ---------------------------------------------------------------------------
# Scenario 2: Rosa never replies and Dana does nothing (G-08)
# Rosa never replies → 12:00 alert → 30-min timer → Elena called automatically
# Rows exercised: 1, 8, 13
# End state: BACKUP_CALLING
# ---------------------------------------------------------------------------

def test_scenario_rosa_no_reply_dana_no_action():
    """Rosa never replies → 12:00 → 30-min timer → Elena called automatically."""
    ep = make_episode(
        person_id="rosa",
        state="SCHEDULED",
        has_primary=True,
        has_local_contact=True,
        elder_contacts_today=0,
    )

    # Row 1: check-in at 10:00
    ev1 = make_event("checkin_due", event_id="e1", time="2026-07-09T10:00:00")
    ep, acts = step(ep, ev1)
    assert ep["state"] == "AWAITING_ELDER"

    # Row 8: 12:00 no reply, has primary → PRIMARY_ALERTED, reason no_reply
    ev2 = make_event("retry_due", event_id="e2", time="2026-07-09T12:00:00")
    ep, acts = step(ep, ev2)
    assert ep["state"] == "PRIMARY_ALERTED", f"After row 8: {ep['state']}"
    assert ep["reason"] == "no_reply"
    assert "urgent_alert_primary" in action_names(acts)

    # Row 13: 30 minutes, no action by primary → BACKUP_CALLING
    ev3 = make_event("primary_timeout", event_id="e3", time="2026-07-09T12:30:00")
    ep, acts = step(ep, ev3)
    assert ep["state"] == "BACKUP_CALLING", f"After row 13: {ep['state']}"
    assert "call_local_contact_auto" in action_names(acts)
    assert "tell_primary_auto" in action_names(acts)


# ---------------------------------------------------------------------------
# Scenario 3: Walter never answers (G-07)
# One episode, three step() calls
# Rows exercised: 1, 8a, 10
# End state: NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_scenario_walter_never_answers():
    """Walter: 10:00 no answer → 12:00 no answer → unanswered, no primary/local → NEEDS_PERSON."""
    ep = make_episode(
        person_id="walter",
        state="SCHEDULED",
        has_primary=False,
        has_local_contact=False,
        elder_contacts_today=0,
        names={
            "elder": "Walter",
            "primary": None,
            "contact": None,
            "pronoun": "he",
            "possessive": "his",
        },
    )

    # Row 1: check-in due at 10:00 (voice call; Walter has no primary)
    ev1 = make_event("checkin_due", event_id="e1", time="2026-07-09T10:00:00")
    ep, acts = step(ep, ev1)
    assert ep["state"] == "AWAITING_ELDER", f"After row 1: {ep['state']}"
    assert "send_checkin" in action_names(acts)

    # Row 8a: retry at 12:00, no primary → AWAITING_ELDER (stays)
    ev2 = make_event("retry_due", event_id="e2", time="2026-07-09T12:00:00")
    ep, acts = step(ep, ev2)
    assert ep["state"] == "AWAITING_ELDER", f"After row 8a: {ep['state']}"
    assert "call_elder" in action_names(acts)

    # Row 10: 12:00 call unanswered, no primary, no local → NEEDS_PERSON
    ev3 = make_event("elder_call_unanswered", event_id="e3", time="2026-07-09T12:05:00")
    ep, acts = step(ep, ev3)
    assert ep["state"] == "NEEDS_PERSON", f"After row 10: {ep['state']}"
    assert ep["reason"] == "no_reply"


# ---------------------------------------------------------------------------
# Scenario 4: Gloria — no primary, local contact called twice, not reached
# Rows exercised: 6, 17, 18
# End state: NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_scenario_gloria_t():
    """Gloria replies 2 (no primary, local opted in) → no pickup twice → NEEDS_PERSON."""
    ep = make_episode(
        person_id="gloria",
        state="AWAITING_ELDER",
        has_primary=False,
        has_local_contact=True,
        backup_call_attempts=0,
        names={
            "elder": "Gloria",
            "primary": None,
            "contact": "Marie",
            "pronoun": "she",
            "possessive": "her",
        },
    )

    # Row 6: Gloria replies 2 → call local contact
    ev1 = make_event("elder_reply", payload={"reply": "2"}, event_id="e1",
                     time="2026-07-09T10:07:00")
    ep, acts = step(ep, ev1)
    assert ep["state"] == "BACKUP_CALLING", f"After row 6: {ep['state']}"
    assert ep["reason"] == "ac"
    assert "call_local_contact" in action_names(acts)

    # Row 17: no pickup first attempt
    ev2 = make_event("local_no_pickup", event_id="e2", time="2026-07-09T10:08:00")
    ep, acts = step(ep, ev2)
    assert ep["state"] == "BACKUP_CALLING", f"After row 17: {ep['state']}"
    assert "retry_local_contact" in action_names(acts)

    # Row 18: no pickup second attempt → NEEDS_PERSON
    ev3 = make_event("local_no_pickup", event_id="e3", time="2026-07-09T10:18:00")
    ep, acts = step(ep, ev3)
    assert ep["state"] == "NEEDS_PERSON", f"After row 18: {ep['state']}"
    # No primary to tell (but no crash)


# ---------------------------------------------------------------------------
# Scenario 5: Rosa replies 1 before callback (G-02)
# Row 23a: state unchanged, reason still ac, Elena's callback not cancelled
# Rows exercised: 3, 12, 15, 23a, 19
# ---------------------------------------------------------------------------

def test_scenario_rosa_replies_1_before_callback():
    """Rosa 2 → Dana asks Elena → Elena 1 → Rosa replies 1 (row 23a) → callback 1 → CONFIRMED."""
    ep = make_episode(
        person_id="rosa",
        state="AWAITING_ELDER",
        has_primary=True,
        has_local_contact=True,
    )

    # Row 3: Rosa replies 2
    ev1 = make_event("elder_reply", payload={"reply": "2"}, event_id="e1",
                     time="2026-07-09T10:07:00")
    ep, acts = step(ep, ev1)
    assert ep["state"] == "PRIMARY_ALERTED"
    assert ep["reason"] == "ac"

    # Row 12: Dana taps ask
    ev2 = make_event("primary_tap_ask", event_id="e2", time="2026-07-09T10:08:00")
    ep, acts = step(ep, ev2)
    assert ep["state"] == "BACKUP_CALLING"

    # Row 15: Elena presses 1
    ev3 = make_event("local_key", payload={"key": "1"}, event_id="e3",
                     time="2026-07-09T10:09:00")
    ep, acts = step(ep, ev3)
    assert ep["state"] == "BACKUP_CHECKING"

    # Row 23a: Rosa replies 1 (reason ac → state unchanged per G-02)
    ev4 = make_event("elder_reply", payload={"reply": "1"}, event_id="e4",
                     time="2026-07-09T10:15:00")
    ep, acts = step(ep, ev4)
    assert ep["state"] == "BACKUP_CHECKING", "State must stay BACKUP_CHECKING (row 23a)"
    assert ep["reason"] == "ac", "Reason must still be 'ac'"
    assert "tell_primary_elder_now_ok" in action_names(acts)
    # G-02: Elena's callback is NOT cancelled; no cancel action
    assert "cancel_pending_local" not in action_names(acts)

    # Row 19: callback — Elena presses 1
    ev5 = make_event("callback_key", payload={"key": "1"}, event_id="e5",
                     time="2026-07-09T10:29:00")
    ep, acts = step(ep, ev5)
    assert ep["state"] == "CONFIRMED"
    assert ep["closed_by"] == "local_contact"


# ---------------------------------------------------------------------------
# Scenario 6: Request at 19:55 (G-04)
# Rosa 2 at 19:50 → Dana asks 19:55 → Elena 1 at 19:56 → 20:00 window closes (27a)
# → callback at 20:16 Elena 1 → CONFIRMED
# Then primary_timeout event arrives at 20:20 (no match; already left PRIMARY_ALERTED)
# Rows exercised: 3, 12, 15, 27a, 19
# ---------------------------------------------------------------------------

def test_scenario_request_at_1955():
    """Request at 19:55 → 20:00 window closes (27a, unchanged) → callback 20:16 → CONFIRMED."""
    ep = make_episode(
        person_id="rosa",
        state="AWAITING_ELDER",
        has_primary=True,
        has_local_contact=True,
    )

    # Row 3: Rosa replies 2 at 19:50
    ev1 = make_event("elder_reply", payload={"reply": "2"}, event_id="e1",
                     time="2026-07-09T19:50:00")
    ep, acts = step(ep, ev1)
    assert ep["state"] == "PRIMARY_ALERTED"
    assert ep["reason"] == "ac"

    # Row 12: Dana taps Ask at 19:55
    ev2 = make_event("primary_tap_ask", event_id="e2", time="2026-07-09T19:55:00")
    ep, acts = step(ep, ev2)
    assert ep["state"] == "BACKUP_CALLING"

    # Row 15: Elena presses 1 at 19:56
    ev3 = make_event("local_key", payload={"key": "1"}, event_id="e3",
                     time="2026-07-09T19:56:00")
    ep, acts = step(ep, ev3)
    assert ep["state"] == "BACKUP_CHECKING"
    assert "schedule_callback" in action_names(acts)

    # Row 27a: 20:00 window closes → state unchanged (let in-flight call finish)
    ev4 = make_event("window_closes", event_id="e4", time="2026-07-09T20:00:00")
    ep, acts = step(ep, ev4)
    assert ep["state"] == "BACKUP_CHECKING", "Row 27a: state must remain BACKUP_CHECKING"
    assert "note_window_closed_in_flight" in action_names(acts)

    # Row 19: callback at 20:16 — Elena presses 1 → CONFIRMED
    ev5 = make_event("callback_key", payload={"key": "1"}, event_id="e5",
                     time="2026-07-09T20:16:00")
    ep, acts = step(ep, ev5)
    assert ep["state"] == "CONFIRMED"
    assert ep["closed_by"] == "local_contact"

    # G-04: Primary timeout event from 20:20 arrives; episode no longer in PRIMARY_ALERTED
    # → no matching row → no action, no state change
    ev6 = make_event("primary_timeout", event_id="e6", time="2026-07-09T20:20:00")
    ep, acts = step(ep, ev6)
    assert acts == [], "primary_timeout in CONFIRMED state must produce no actions"
    assert ep["state"] == "CONFIRMED"
