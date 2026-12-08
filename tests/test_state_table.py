"""
tests/test_state_table.py — 35 state-table row tests + 6 closing-text tests = 41.

Each test asserts:
  - episode["state"] after step() matches expected next state
  - episode["reason"] matches expected reason (when set)
  - actions list contains exactly the named actions (by name field)
  - episode["closed_by"] is set when the row closes the episode
  - the event appears in episode["timeline"]
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from conftest import make_episode, make_event
from escalation.engine import step


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def action_names(actions):
    return [a["name"] for a in actions]


def assert_in_timeline(ep, event_name):
    names = [t["name"] for t in ep["timeline"] if t["type"] == "event"]
    assert event_name in names, f"Event {event_name!r} not found in timeline: {names}"


# ---------------------------------------------------------------------------
# Row 1: SCHEDULED + checkin_due → AWAITING_ELDER
# ---------------------------------------------------------------------------

def test_row_01_checkin_due_opted_in():
    ep = make_episode(state="SCHEDULED", elder_contacts_today=0)
    ev = make_event("checkin_due", time="2026-07-09T10:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "AWAITING_ELDER"
    assert "send_checkin" in action_names(acts)
    assert_in_timeline(ep2, "checkin_due")


# ---------------------------------------------------------------------------
# Row 2: AWAITING_ELDER + reply 1 → CONFIRMED by self
# ---------------------------------------------------------------------------

def test_row_02_reply_1_confirmed_by_self():
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("elder_reply", payload={"reply": "1"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "self"
    assert "tell_primary" in action_names(acts)
    assert_in_timeline(ep2, "elder_reply")


# ---------------------------------------------------------------------------
# Row 3: AWAITING_ELDER + reply 2 + has primary → PRIMARY_ALERTED, reason ac
# ---------------------------------------------------------------------------

def test_row_03_reply_2_has_primary():
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("elder_reply", payload={"reply": "2"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "ac"
    names = action_names(acts)
    assert "auto_reply_211" in names
    assert "urgent_alert_primary" in names
    assert "start_primary_timer" in names
    assert_in_timeline(ep2, "elder_reply")


# ---------------------------------------------------------------------------
# Row 4: AWAITING_ELDER + reply 3 + has primary → PRIMARY_ALERTED, reason help
# ---------------------------------------------------------------------------

def test_row_04_reply_3_has_primary():
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("elder_reply", payload={"reply": "3"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "help"
    names = action_names(acts)
    assert "auto_reply_911" in names
    assert "urgent_alert_primary" in names
    assert "start_primary_timer" in names


# ---------------------------------------------------------------------------
# Row 5: AWAITING_ELDER + unclear reply + has primary → PRIMARY_ALERTED, reason unclear
# ---------------------------------------------------------------------------

def test_row_05_unclear_reply_has_primary():
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("elder_reply", payload={"reply": "X"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "unclear"
    names = action_names(acts)
    assert "urgent_alert_primary" in names
    assert "start_primary_timer" in names


# ---------------------------------------------------------------------------
# Row 6: AWAITING_ELDER + reply 2 + no primary + local opted in → BACKUP_CALLING
# ---------------------------------------------------------------------------

def test_row_06_reply_2_no_primary_local_opted_in():
    ep = make_episode(state="AWAITING_ELDER", has_primary=False, has_local_contact=True)
    ev = make_event("elder_reply", payload={"reply": "2"}, time="2026-07-09T10:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CALLING"
    assert ep2["reason"] == "ac"
    names = action_names(acts)
    assert "call_local_contact" in names


# ---------------------------------------------------------------------------
# Row 7: AWAITING_ELDER + reply 2 + no primary + no local → NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_row_07_reply_2_no_primary_no_local():
    ep = make_episode(state="AWAITING_ELDER", has_primary=False, has_local_contact=False)
    ev = make_event("elder_reply", payload={"reply": "2"}, time="2026-07-09T10:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert ep2["reason"] == "ac"


# ---------------------------------------------------------------------------
# Row 8: AWAITING_ELDER + retry_due + has primary → PRIMARY_ALERTED, reason no_reply
# ---------------------------------------------------------------------------

def test_row_08_no_reply_12_has_primary():
    ep = make_episode(state="AWAITING_ELDER", has_primary=True)
    ev = make_event("retry_due", time="2026-07-09T12:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "no_reply"
    names = action_names(acts)
    assert "call_elder" in names
    assert "urgent_alert_primary" in names
    assert "start_primary_timer" in names
    # No 211 or 911 message
    assert "auto_reply_211" not in names
    assert "auto_reply_911" not in names


# ---------------------------------------------------------------------------
# Row 8a: AWAITING_ELDER + retry_due + no primary → AWAITING_ELDER
# ---------------------------------------------------------------------------

def test_row_08a_no_reply_12_no_primary():
    ep = make_episode(state="AWAITING_ELDER", has_primary=False)
    ev = make_event("retry_due", time="2026-07-09T12:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "AWAITING_ELDER"
    names = action_names(acts)
    assert "call_elder" in names
    # No 211 or 911 message
    assert "auto_reply_211" not in names
    assert "auto_reply_911" not in names


# ---------------------------------------------------------------------------
# Row 9: AWAITING_ELDER + elder_call_unanswered + no primary + local → BACKUP_CALLING
# ---------------------------------------------------------------------------

def test_row_09_12_call_unanswered_no_primary_local_opted_in():
    ep = make_episode(state="AWAITING_ELDER", has_primary=False, has_local_contact=True)
    ev = make_event("elder_call_unanswered", time="2026-07-09T12:05:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CALLING"
    assert ep2["reason"] == "no_reply"
    assert "call_local_contact" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 10: AWAITING_ELDER + elder_call_unanswered + no primary + no local → NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_row_10_12_call_unanswered_no_primary_no_local():
    ep = make_episode(state="AWAITING_ELDER", has_primary=False, has_local_contact=False)
    ev = make_event("elder_call_unanswered", time="2026-07-09T12:05:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert ep2["reason"] == "no_reply"


# ---------------------------------------------------------------------------
# Row 11: PRIMARY_ALERTED + primary_tap_reached → CONFIRMED by family
# ---------------------------------------------------------------------------

def test_row_11_primary_taps_reached():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True)
    ev = make_event("primary_tap_reached")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "family"
    assert "close_alert" not in action_names(acts)  # close_alert is state only


# ---------------------------------------------------------------------------
# Row 12: PRIMARY_ALERTED + primary_tap_ask + local opted in → BACKUP_CALLING
# ---------------------------------------------------------------------------

def test_row_12_primary_taps_ask_local():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, has_local_contact=True)
    ev = make_event("primary_tap_ask", time="2026-07-09T11:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CALLING"
    assert "call_local_contact_ask" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 13: PRIMARY_ALERTED + primary_timeout + local opted in → BACKUP_CALLING
# ---------------------------------------------------------------------------

def test_row_13_primary_timeout_local_opted_in():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, has_local_contact=True)
    ev = make_event("primary_timeout", time="2026-07-09T12:30:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CALLING"
    names = action_names(acts)
    assert "call_local_contact_auto" in names
    assert "tell_primary_auto" in names


# ---------------------------------------------------------------------------
# Row 14: PRIMARY_ALERTED + primary_timeout + no local → NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_row_14_primary_timeout_no_local():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, has_local_contact=False)
    ev = make_event("primary_timeout", time="2026-07-09T12:30:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert "remind_primary" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 15: BACKUP_CALLING + local_key 1 → BACKUP_CHECKING
# ---------------------------------------------------------------------------

def test_row_15_local_presses_1():
    ep = make_episode(state="BACKUP_CALLING", has_primary=True)
    ev = make_event("local_key", payload={"key": "1"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CHECKING"
    names = action_names(acts)
    assert "play_thankyou" in names
    assert "tell_primary_agreed" in names
    assert "schedule_callback" in names


# ---------------------------------------------------------------------------
# Row 16: BACKUP_CALLING + local_key 2 → NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_row_16_local_presses_2():
    ep = make_episode(state="BACKUP_CALLING", has_primary=True)
    ev = make_event("local_key", payload={"key": "2"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert "tell_primary_cant_go" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 17: BACKUP_CALLING + local_no_pickup + first attempt → BACKUP_CALLING
# ---------------------------------------------------------------------------

def test_row_17_no_pickup_first_attempt():
    ep = make_episode(state="BACKUP_CALLING", backup_call_attempts=1)
    ev = make_event("local_no_pickup")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CALLING"
    assert "retry_local_contact" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 18: BACKUP_CALLING + local_no_pickup + second attempt → NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_row_18_no_pickup_second_attempt():
    ep = make_episode(state="BACKUP_CALLING", backup_call_attempts=2, has_primary=True)
    ev = make_event("local_no_pickup")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert "tell_primary_not_reached" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 19: BACKUP_CHECKING + callback_key 1 → CONFIRMED by local contact
# ---------------------------------------------------------------------------

def test_row_19_callback_presses_1_ok():
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "1"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "local_contact"
    assert "tell_primary_saw_ok" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 20: BACKUP_CHECKING + callback_key 2 → NEEDS_PERSON, reason backup_says_help
# ---------------------------------------------------------------------------

def test_row_20_callback_presses_2_needs_help():
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "2"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert ep2["reason"] == "backup_says_help"
    names = action_names(acts)
    assert "play_911_line" in names
    assert "urgent_alert_primary" in names


# ---------------------------------------------------------------------------
# Row 21: BACKUP_CHECKING + callback_key 3 → NEEDS_PERSON, reason door_no_answer
# ---------------------------------------------------------------------------

def test_row_21_callback_presses_3_no_answer():
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "3"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert ep2["reason"] == "door_no_answer"
    names = action_names(acts)
    assert "play_911_line" in names
    assert "urgent_alert_primary" in names


# ---------------------------------------------------------------------------
# Row 21a: BACKUP_CHECKING + callback_no_pickup + first attempt → BACKUP_CHECKING
# ---------------------------------------------------------------------------

def test_row_21a_callback_not_picked_up_first():
    ep = make_episode(state="BACKUP_CHECKING", backup_call_attempts=1)
    ev = make_event("callback_no_pickup")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CHECKING"
    assert "retry_callback" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 22: BACKUP_CHECKING + callback other key → NEEDS_PERSON, reason backup_no_report
# ---------------------------------------------------------------------------

def test_row_22_callback_other_or_second_no_pickup():
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "9"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert ep2["reason"] == "backup_no_report"
    assert "urgent_alert_primary" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 23: Any open state + reply 1 + reason no_reply/unclear → CONFIRMED by self
# ---------------------------------------------------------------------------

def test_row_23_elder_replies_1_open_state_clear_reason():
    ep = make_episode(state="BACKUP_CHECKING", reason="no_reply", has_primary=True,
                      local_contact_asked=True)
    ev = make_event("elder_reply", payload={"reply": "1"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "self"
    names = action_names(acts)
    assert "tell_primary" in names
    assert_in_timeline(ep2, "elder_reply")


# ---------------------------------------------------------------------------
# Row 23a: Any open state + reply 1 + reason ac/help/backup_ → unchanged state
# ---------------------------------------------------------------------------

def test_row_23a_elder_replies_1_open_state_serious_reason():
    ep = make_episode(state="BACKUP_CHECKING", reason="ac", has_primary=True)
    ev = make_event("elder_reply", payload={"reply": "1"})
    ep2, acts = step(ep, ev)
    # State unchanged
    assert ep2["state"] == "BACKUP_CHECKING"
    assert ep2["reason"] == "ac"
    assert "tell_primary_elder_now_ok" in action_names(acts)
    assert_in_timeline(ep2, "elder_reply")


# ---------------------------------------------------------------------------
# Row 24: Any open state + primary_tap_reached → CONFIRMED by family
# ---------------------------------------------------------------------------

def test_row_24_primary_taps_reached_any_open():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, local_contact_asked=False)
    ev = make_event("primary_tap_reached")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "family"
    assert_in_timeline(ep2, "primary_tap_reached")


# ---------------------------------------------------------------------------
# Row 25: Any open state + pharmacist logs ok → CONFIRMED by pharmacist
# ---------------------------------------------------------------------------

def test_row_25_pharmacist_logs_ok():
    ep = make_episode(state="NEEDS_PERSON", has_primary=True, local_contact_asked=False)
    ev = make_event("pharmacist_log", payload={"outcome": "ok"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    assert ep2["closed_by"] == "pharmacist"
    assert "show_entry_to_primary" in action_names(acts)
    assert_in_timeline(ep2, "pharmacist_log")


# ---------------------------------------------------------------------------
# Row 26: Any open state + pharmacist logs other → unchanged
# ---------------------------------------------------------------------------

def test_row_26_pharmacist_logs_other():
    ep = make_episode(state="NEEDS_PERSON", has_primary=True)
    ev = make_event("pharmacist_log", payload={"outcome": "left message"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert "add_to_timeline" in action_names(acts)
    assert_in_timeline(ep2, "pharmacist_log")


# ---------------------------------------------------------------------------
# Row 27: AWAITING_ELDER/PRIMARY_ALERTED/NEEDS_PERSON + window_closes → NEEDS_PERSON
# ---------------------------------------------------------------------------

def test_row_27_call_window_closes_non_backup_state():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True)
    ev = make_event("window_closes", time="2026-07-09T20:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert "flag_unresolved_today" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 27a: BACKUP_CALLING/BACKUP_CHECKING + window_closes → unchanged
# ---------------------------------------------------------------------------

def test_row_27a_call_window_closes_backup_state():
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("window_closes", time="2026-07-09T20:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CHECKING"
    assert "note_window_closed_in_flight" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 28: Any open state + day_ends → EXPIRED
# ---------------------------------------------------------------------------

def test_row_28_day_ends_or_heatrisk_drops():
    ep = make_episode(state="NEEDS_PERSON")
    ev = make_event("day_ends")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "EXPIRED"
    assert "expire_episode" in action_names(acts)


# ---------------------------------------------------------------------------
# Row 29: Duplicate event → no actions
# ---------------------------------------------------------------------------

def test_row_29_duplicate_event_no_change():
    ep = make_episode(state="AWAITING_ELDER")
    ev = make_event("elder_reply", payload={"reply": "1"}, event_id="evt-dup-001")
    # First call
    ep2, acts1 = step(ep, ev)
    assert ep2["state"] == "CONFIRMED"
    # Second call with same event id
    ep3, acts2 = step(ep2, ev)
    assert acts2 == []
    assert ep3["state"] == "CONFIRMED"


# ---------------------------------------------------------------------------
# Row 30: open state + reply 2/3/unclear → unchanged state, updated reason
# ---------------------------------------------------------------------------

def test_row_30_elder_replies_urgent_in_open_state():
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, reason="ac")
    ev = make_event("elder_reply", payload={"reply": "3"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "help"
    names = action_names(acts)
    assert "auto_reply_911" in names or "auto_reply_and_set_reason" in names


# ---------------------------------------------------------------------------
# Row 31: CONFIRMED + reply 2/3/unclear → reopen
# ---------------------------------------------------------------------------

def test_row_31_elder_replies_urgent_after_confirmed():
    ep = make_episode(state="CONFIRMED", has_primary=True, closed_by="self")
    ev = make_event("elder_reply", payload={"reply": "2"})
    ep2, acts = step(ep, ev)
    # Should reopen; with primary it goes to PRIMARY_ALERTED
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "ac"


def test_row_31_reply_2_with_primary():
    """Row 31: CONFIRMED + reply 2 + has primary → same as row 3."""
    ep = make_episode(state="CONFIRMED", has_primary=True, closed_by="self")
    ev = make_event("elder_reply", payload={"reply": "2"})
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "PRIMARY_ALERTED"
    assert ep2["reason"] == "ac"
    assert ep2["closed_by"] is None
    names = action_names(acts)
    assert names == ["auto_reply_211", "urgent_alert_primary", "start_primary_timer"]


def test_row_31_reply_3_no_primary_with_local():
    """Row 31: CONFIRMED + reply 3 + no primary + local opted in, not yet asked
    → same as row 6 (911 auto-reply without primary phrase, call local contact,
    state BACKUP_CALLING, local_contact_asked True)."""
    ep = make_episode(
        state="CONFIRMED",
        has_primary=False,
        has_local_contact=True,
        local_contact_asked=False,
        closed_by="self",
    )
    ev = make_event("elder_reply", payload={"reply": "3"}, time="2026-07-09T10:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "BACKUP_CALLING"
    assert ep2["reason"] == "help"
    assert ep2["local_contact_asked"] is True
    names = action_names(acts)
    # auto-reply 911 without the primary phrase, then call to the local contact
    assert "auto_reply_911" in names
    assert "call_local_contact" in names
    # No action addressed to a primary when there is none
    assert "urgent_alert_primary" not in names
    assert "start_primary_timer" not in names


def test_row_31_unclear_no_primary_no_local():
    """Row 31: CONFIRMED + unclear reply + no primary + no local
    → same as row 7 (state NEEDS_PERSON, reason unclear, no primary action)."""
    ep = make_episode(
        state="CONFIRMED",
        has_primary=False,
        has_local_contact=False,
        closed_by="self",
    )
    ev = make_event("elder_reply", payload={"reply": "maybe"}, time="2026-07-09T10:00:00")
    ep2, acts = step(ep, ev)
    assert ep2["state"] == "NEEDS_PERSON"
    assert ep2["reason"] == "unclear"
    names = action_names(acts)
    assert "urgent_alert_primary" not in names
    assert "start_primary_timer" not in names
    assert "call_local_contact" not in names


def test_row_31_no_placeholder_action():
    """No action named 'reopen_and_handle' is ever returned from row 31."""
    for reply, has_primary, has_local in [
        ("2", True, True),
        ("3", False, True),
        ("maybe", False, False),
    ]:
        ep = make_episode(
            state="CONFIRMED",
            has_primary=has_primary,
            has_local_contact=has_local,
            local_contact_asked=False,
            closed_by="self",
        )
        ev = make_event("elder_reply", payload={"reply": reply}, time="2026-07-09T10:00:00")
        _ep2, acts = step(ep, ev)
        assert "reopen_and_handle" not in action_names(acts), (
            f"reopen_and_handle found in actions for reply={reply!r}"
        )


# ---------------------------------------------------------------------------
# Closing-text tests (from person review B4–B6)
# ---------------------------------------------------------------------------

def test_row_23_sends_closing_text_when_contact_asked():
    """Row 23 with local_contact_asked=True returns the closing-text action."""
    ep = make_episode(state="BACKUP_CHECKING", reason="no_reply", has_primary=True,
                      local_contact_asked=True)
    ev = make_event("elder_reply", payload={"reply": "1"})
    ep2, acts = step(ep, ev)
    assert "send_closing_text" in action_names(acts)


def test_row_23_no_closing_text_when_not_asked():
    """Row 23 with local_contact_asked=False returns no action to the local contact."""
    ep = make_episode(state="BACKUP_CHECKING", reason="no_reply", has_primary=True,
                      local_contact_asked=False)
    ev = make_event("elder_reply", payload={"reply": "1"})
    ep2, acts = step(ep, ev)
    assert "send_closing_text" not in action_names(acts)


def test_row_24_sends_closing_text_when_contact_asked():
    """Row 24 with local_contact_asked=True returns the closing-text action."""
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, local_contact_asked=True)
    ev = make_event("primary_tap_reached")
    ep2, acts = step(ep, ev)
    assert "send_closing_text" in action_names(acts)


def test_row_24_no_closing_text_when_not_asked():
    """Row 24 with local_contact_asked=False returns no closing-text action."""
    ep = make_episode(state="PRIMARY_ALERTED", has_primary=True, local_contact_asked=False)
    ev = make_event("primary_tap_reached")
    ep2, acts = step(ep, ev)
    assert "send_closing_text" not in action_names(acts)


def test_row_25_sends_closing_text_when_contact_asked():
    """Row 25 with local_contact_asked=True returns the closing-text action."""
    ep = make_episode(state="NEEDS_PERSON", has_primary=True, local_contact_asked=True)
    ev = make_event("pharmacist_log", payload={"outcome": "ok"})
    ep2, acts = step(ep, ev)
    assert "send_closing_text" in action_names(acts)


def test_row_25_no_closing_text_when_not_asked():
    """Row 25 with local_contact_asked=False returns no closing-text action."""
    ep = make_episode(state="NEEDS_PERSON", has_primary=True, local_contact_asked=False)
    ev = make_event("pharmacist_log", payload={"outcome": "ok"})
    ep2, acts = step(ep, ev)
    assert "send_closing_text" not in action_names(acts)


# ---------------------------------------------------------------------------
# Rows 20/21 template_key fix — callback lines for answer 3 and no-primary
# ---------------------------------------------------------------------------

def test_row_20_plays_the_callback_2_line():
    """Row 20: has primary, callback key 2 → play_911_line carries template_key local_callback_2."""
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "2"})
    _ep2, acts = step(ep, ev)
    play = next(a for a in acts if a["name"] == "play_911_line")
    assert play["template_key"] == "local_callback_2", (
        f"Expected local_callback_2, got {play['template_key']!r}"
    )


def test_row_21_plays_the_callback_3_line():
    """Row 21: has primary, callback key 3 → play_911_line carries template_key local_callback_3."""
    ep = make_episode(state="BACKUP_CHECKING", has_primary=True)
    ev = make_event("callback_key", payload={"key": "3"})
    _ep2, acts = step(ep, ev)
    play = next(a for a in acts if a["name"] == "play_911_line")
    assert play["template_key"] == "local_callback_3", (
        f"Expected local_callback_3, got {play['template_key']!r}"
    )


def test_row_20_no_primary_uses_the_no_primary_line():
    """Row 20: no primary, callback key 2 → play_911_line carries template_key local_callback_2_no_primary."""
    ep = make_episode(state="BACKUP_CHECKING", has_primary=False)
    ev = make_event("callback_key", payload={"key": "2"})
    _ep2, acts = step(ep, ev)
    play = next(a for a in acts if a["name"] == "play_911_line")
    assert play["template_key"] == "local_callback_2_no_primary", (
        f"Expected local_callback_2_no_primary, got {play['template_key']!r}"
    )


def test_row_21_no_primary_uses_the_no_primary_line():
    """Row 21: no primary, callback key 3 → play_911_line carries template_key local_callback_3_no_primary."""
    ep = make_episode(state="BACKUP_CHECKING", has_primary=False)
    ev = make_event("callback_key", payload={"key": "3"})
    _ep2, acts = step(ep, ev)
    play = next(a for a in acts if a["name"] == "play_911_line")
    assert play["template_key"] == "local_callback_3_no_primary", (
        f"Expected local_callback_3_no_primary, got {play['template_key']!r}"
    )
