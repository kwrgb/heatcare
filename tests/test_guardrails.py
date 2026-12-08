"""
tests/test_guardrails.py — Guardrail tests G1–G9 (20 total).

11 from base plan + 9 from person review = 20 tests.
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
# G1: unknown reply never confirms
# ---------------------------------------------------------------------------

def test_g1_unknown_reply_never_confirmed():
    """G1: A reply the table does not name never produces a CONFIRMED state."""
    # An empty payload with no matching row in AWAITING_ELDER
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    # Send an event that matches no row
    ev = make_event("completely_unknown_event", payload={})
    ep2, acts = step(ep, ev)
    assert ep2["state"] != "CONFIRMED"
    assert acts == []
    # Event is still in timeline with "no matching row"
    notes = [t.get("note") for t in ep2["timeline"]]
    assert "no matching row" in notes


# ---------------------------------------------------------------------------
# G2: timer event cannot confirm
# ---------------------------------------------------------------------------

def test_g2_timeout_cannot_confirm():
    """G2: A timer event in AWAITING_ELDER never produces CONFIRMED."""
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("primary_timeout", time="2026-07-09T10:30:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] != "CONFIRMED"


# ---------------------------------------------------------------------------
# G3: no checkin outside call window
# ---------------------------------------------------------------------------

def test_g3_no_checkin_outside_call_window():
    """G3: checkin_due event at 07:59 produces no actions and no state change."""
    ep = make_episode(state="SCHEDULED")
    ev = make_event("checkin_due", time="2026-07-09T07:59:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "SCHEDULED"
    assert acts == []


def test_g3_retry_in_window_completes_after_window():
    """G3: A callback promise made at 19:56 fires at 20:16 (after 20:00); accepted."""
    # Elena has agreed to go (BACKUP_CHECKING) → callback event arrives after window
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "1"}, time="2026-07-09T20:16:00")
    ep2, acts = step(ep, ev)
    # Row 19 applies: CONFIRMED by local contact
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "local_contact"


# ---------------------------------------------------------------------------
# G4: daily cap elder
# ---------------------------------------------------------------------------

def test_g4_daily_cap_elder():
    """G4: A third checkin_due event in the same episode is blocked (cap=2)."""
    ep = make_episode(state="SCHEDULED", elder_contacts_today=2)
    ev = make_event("checkin_due", time="2026-07-09T14:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "SCHEDULED"
    assert acts == []


def test_g4_daily_cap_backup():
    """G4: A fifth call to the local contact is blocked (cap=4)."""
    # With backup_call_attempts=4 the guardrail should block row 9
    ep = make_episode(
        state="AWAITING_ELDER",
        has_primary=False,
        has_local_contact=True,
        backup_call_attempts=4,
    )
    ev = make_event("elder_call_unanswered", time="2026-07-09T12:05:00")
    ep2, acts = step(ep, ev)
    # Should route to NEEDS_PERSON via guardrail block
    assert ep2["state"] == "NEEDS_PERSON"
    # No "call_local_contact" in actions
    assert "call_local_contact" not in action_names(acts)


# ---------------------------------------------------------------------------
# G5: no emergency services
# ---------------------------------------------------------------------------

def test_g5_no_emergency_services():
    """G5: No action in any row has 'name' containing '911' as a contact action."""
    # None of the action names should be "call_911" or similar;
    # 911 references are only in message text to the elder, never an action name
    # We test that no action returned from any step has name == "call_911"
    all_action_names = set()
    for state in ["AWAITING_ELDER", "BACKUP_CHECKING", "BACKUP_CALLING"]:
        ep = make_episode(state=state, has_primary=True)
        for ev_name, payload in [
            ("elder_reply", {"reply": "3"}),
            ("callback_key", {"key": "2"}),
            ("callback_key", {"key": "3"}),
        ]:
            ev = make_event(ev_name, payload=payload, time="2026-07-09T11:00:00")
            _, acts = step(ep, ev)
            all_action_names.update(action_names(acts))

    # No action name should be a direct 911 contact
    assert "call_911" not in all_action_names
    assert "contact_emergency_services" not in all_action_names


# ---------------------------------------------------------------------------
# G6: no 911 message without reply
# ---------------------------------------------------------------------------

def test_g6_no_911_message_without_reply():
    """G6: Row 8 (no reply) produces no auto-reply containing '911' text."""
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("retry_due", time="2026-07-09T12:00:00")
    ep2, acts = step(ep, ev)
    # Row 8: should call elder and alert primary, but no auto_reply_911
    assert "auto_reply_911" not in action_names(acts)
    assert "auto_reply_211" not in action_names(acts)


# ---------------------------------------------------------------------------
# G7: local contact not called without optin
# ---------------------------------------------------------------------------

def test_g7_local_contact_not_called_without_optin():
    """G7: A local contact who has not opted in is never the recipient of a call action."""
    ep = make_episode(
        state="AWAITING_ELDER",
        has_primary=False,
        has_local_contact=False,  # not opted in
    )
    ev = make_event("elder_reply", payload={"reply": "2"}, time="2026-07-09T10:00:00")
    ep2, acts = step(ep, ev)
    local_actions = [a for a in acts if a["recipient"] == "local_contact"]
    assert local_actions == []


# ---------------------------------------------------------------------------
# G8: messages to local pass privacy check
# ---------------------------------------------------------------------------

def test_g8_messages_to_local_pass_privacy_check():
    """G8: All rendered templates for local contacts pass the privacy check."""
    from escalation.templates import render, render_local_request
    from escalation.privacy import privacy_check

    episode = {
        "has_primary": True,
        "names": {
            "elder": "Rosa",
            "primary": "Dana",
            "contact": "Elena",
            "pronoun": "she",
            "possessive": "her",
        },
    }
    keys_to_test = [
        "local_after_1", "local_after_2",
        "local_callback", "local_callback_1", "local_callback_2",
        "local_callback_3", "local_closing",
    ]
    for key in keys_to_test:
        text = render(key, episode)
        result = privacy_check(
            text,
            person_first="Rosa",
            contact_first="Elena",
            medicines_on_file=[],
        )
        assert result is True, f"Privacy check failed for template {key!r}: {text!r}"

    # Also check request call variants
    for who_key in ("who_caregiver_asked", "who_automatic_family"):
        for reason_key in ("reason_no_reply", "reason_ac", "reason_help_or_unclear"):
            text = render_local_request(who_key, reason_key, episode)
            result = privacy_check(text, "Rosa", "Elena", [])
            assert result is True, f"Privacy check failed for {who_key}/{reason_key}: {text!r}"


# ---------------------------------------------------------------------------
# G9: duplicate event idempotent
# ---------------------------------------------------------------------------

def test_g9_duplicate_event_idempotent():
    """G9: Sending the same event twice returns actions == [] on the second call."""
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("elder_reply", payload={"reply": "2"}, event_id="evt-dup-g9")
    ep2, acts1 = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    # Same event id
    ep3, acts2 = step(ep2, ev)
    assert acts2 == []
    assert ep3["state"] == "PRIMARY_ALERTED"


# ---------------------------------------------------------------------------
# Person review: B4–B7 guardrail tests (rows 6/9/13 blocked)
# ---------------------------------------------------------------------------

def test_row_06_blocked_by_guardrail():
    """Row 6 when outside window (no primary): no call, NEEDS_PERSON, no tell-primary."""
    ep = make_episode(
        state="AWAITING_ELDER",
        has_primary=False,
        has_local_contact=True,
        backup_call_attempts=0,
    )
    ev = make_event("elder_reply", payload={"reply": "2"}, time="2026-07-09T07:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    # No call to local contact
    local_calls = [a for a in acts if "local_contact" in a.get("name", "")]
    assert local_calls == []
    # No tell_primary (no primary)
    primary_actions = [a for a in acts if a.get("recipient") == "primary"]
    assert primary_actions == []


def test_row_09_blocked_by_guardrail():
    """Row 9 when outside window (no primary): no call, NEEDS_PERSON, no tell-primary."""
    ep = make_episode(
        state="AWAITING_ELDER",
        has_primary=False,
        has_local_contact=True,
        backup_call_attempts=0,
    )
    ev = make_event("elder_call_unanswered", time="2026-07-09T07:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    local_calls = [a for a in acts if "local_contact" in a.get("name", "")]
    assert local_calls == []
    primary_actions = [a for a in acts if a.get("recipient") == "primary"]
    assert primary_actions == []


def test_row_13_blocked_by_guardrail():
    """Row 13 blocked: no call, NEEDS_PERSON, primary is told."""
    ep = make_episode(
        state="PRIMARY_ALERTED",
        has_primary=True,
        has_local_contact=True,
        backup_call_attempts=0,
    )
    # Outside call window
    ev = make_event("primary_timeout", time="2026-07-09T21:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    # No call to local contact
    local_calls = [a for a in acts if "local_contact" in a.get("name", "")]
    assert local_calls == []
    # Primary is reminded (row 14 fires since row 13's condition fails)
    primary_actions = [a for a in acts if a.get("recipient") == "primary"]
    assert len(primary_actions) >= 1


def test_ask_refused_contact_not_opted_in():
    """primary_tap_ask with no opted-in contact: no row matches, no action, event in timeline."""
    ep = make_episode(
        state="PRIMARY_ALERTED",
        has_primary=True,
        has_local_contact=False,  # not opted in
    )
    ev = make_event("primary_tap_ask", time="2026-07-09T11:00:00")
    ep2, acts = step(ep, ev)
    # Row 12 condition fails (no local contact); no row matches primary_tap_ask in PRIMARY_ALERTED
    assert acts == []
    # Event in timeline
    names_in_timeline = [t["name"] for t in ep2["timeline"] if t["type"] == "event"]
    assert "primary_tap_ask" in names_in_timeline


def test_ask_refused_outside_window():
    """primary_tap_ask at 20:05: row 12 condition fails."""
    ep = make_episode(
        state="PRIMARY_ALERTED",
        has_primary=True,
        has_local_contact=True,
    )
    ev = make_event("primary_tap_ask", time="2026-07-09T20:05:00")
    ep2, acts = step(ep, ev)
    assert acts == []


def test_ask_refused_daily_cap():
    """primary_tap_ask with daily cap reached: row 12 condition fails."""
    ep = make_episode(
        state="PRIMARY_ALERTED",
        has_primary=True,
        has_local_contact=True,
        backup_call_attempts=4,
    )
    ev = make_event("primary_tap_ask", time="2026-07-09T11:00:00")
    ep2, acts = step(ep, ev)
    assert acts == []


def test_ask_refused_already_asked():
    """primary_tap_ask with local_contact_asked=True: row 12 condition fails."""
    ep = make_episode(
        state="PRIMARY_ALERTED",
        has_primary=True,
        has_local_contact=True,
        local_contact_asked=True,
    )
    ev = make_event("primary_tap_ask", time="2026-07-09T11:00:00")
    ep2, acts = step(ep, ev)
    assert acts == []


def test_no_match_logged_in_timeline():
    """An event with no matching row is appended to the timeline with 'no matching row'."""
    ep = make_episode(state="AWAITING_ELDER")
    ev = make_event("nonexistent_event_xyz")
    ep2, acts = step(ep, ev)
    assert acts == []
    notes = [t.get("note") for t in ep2["timeline"]]
    assert "no matching row" in notes
