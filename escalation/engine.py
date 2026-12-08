"""
escalation/engine.py — Pure escalation state machine.

step(episode, event) → (episode, actions)

The 35-row state table is data (ROWS list). No I/O, no side effects.
"""

import copy
import datetime
from escalation.constants import (
    CALL_WINDOW_START,
    CALL_WINDOW_END,
    ELDER_DAILY_CONTACTS,
    BACKUP_DAILY_CALLS,
    OPEN_STATE_VALUES,
    OPEN,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_time(iso_str: str) -> datetime.time:
    """Extract the time part from an ISO-8601 datetime string."""
    dt = datetime.datetime.fromisoformat(iso_str)
    return dt.time()


def _inside_call_window(event_time_str: str) -> bool:
    """Return True if event time is strictly inside [08:00, 20:00)."""
    t = _parse_time(event_time_str)
    return CALL_WINDOW_START <= t < CALL_WINDOW_END


def _make_action(name, recipient="elder", template_key=None, params=None, schedule_in_minutes=None):
    return {
        "name": name,
        "recipient": recipient,
        "template_key": template_key or name,
        "params": params or {},
        "schedule_in_minutes": schedule_in_minutes,
    }


# ---------------------------------------------------------------------------
# State table rows
# ---------------------------------------------------------------------------
#
# Each row dict:
#   row          : int | str (e.g. "8a")
#   state        : str | "OPEN"  (OPEN → any open state)
#   event        : str (event name)
#   condition    : callable(ep, ev) → bool | None (None = always match)
#   action_names : list[str]  (logical action identifiers)
#   next_state   : str | None  (None = unchanged)
#   set_reason   : str | None
#   closed_by    : str | None  ("self"|"family"|"local_contact"|"pharmacist")
#
# The engine iterates the list and applies the FIRST matching row.
# ---------------------------------------------------------------------------

def _has_primary(ep, ev):
    return ep["has_primary"]

def _no_primary(ep, ev):
    return not ep["has_primary"]

def _has_local(ep, ev):
    return ep["has_local_contact"]

def _no_local(ep, ev):
    return not ep["has_local_contact"]

def _no_primary_has_local(ep, ev):
    return not ep["has_primary"] and ep["has_local_contact"]

def _no_primary_no_local(ep, ev):
    return not ep["has_primary"] and not ep["has_local_contact"]

def _reply_1(ep, ev):
    return ev["payload"].get("reply") == "1"

def _reply_2(ep, ev):
    return ev["payload"].get("reply") == "2"

def _reply_3(ep, ev):
    return ev["payload"].get("reply") == "3"

def _reply_unclear(ep, ev):
    return ev["payload"].get("reply") not in ("1", "2", "3", None, "")

def _reply_2_or_3_or_unclear(ep, ev):
    r = ev["payload"].get("reply")
    return r in ("2", "3") or (r not in ("1", None, ""))

def _reply_2_has_primary(ep, ev):
    return _reply_2(ep, ev) and _has_primary(ep, ev)

def _reply_3_has_primary(ep, ev):
    return _reply_3(ep, ev) and _has_primary(ep, ev)

def _reply_unclear_has_primary(ep, ev):
    return _reply_unclear(ep, ev) and _has_primary(ep, ev)

def _reply_2_no_primary_local(ep, ev):
    return _reply_2(ep, ev) and _no_primary_has_local(ep, ev)

def _reply_3_no_primary_local(ep, ev):
    return _reply_3(ep, ev) and _no_primary_has_local(ep, ev)

def _reply_unclear_no_primary_local(ep, ev):
    return _reply_unclear(ep, ev) and _no_primary_has_local(ep, ev)

def _reply_2_no_primary_no_local(ep, ev):
    return _reply_2(ep, ev) and _no_primary_no_local(ep, ev)

def _reply_3_no_primary_no_local(ep, ev):
    return _reply_3(ep, ev) and _no_primary_no_local(ep, ev)

def _reply_unclear_no_primary_no_local(ep, ev):
    return _reply_unclear(ep, ev) and _no_primary_no_local(ep, ev)

def _inside_window_under_cap(ep, ev):
    """Inside call window and under backup daily cap."""
    return _inside_call_window(ev["time"]) and ep["backup_call_attempts"] < BACKUP_DAILY_CALLS

def _row12_condition(ep, ev):
    """Row 12: local contact opted in, inside call window, under daily cap,
    ask button not yet used (a local contact is asked at most once per episode)."""
    return (
        ep["has_local_contact"]
        and _inside_call_window(ev["time"])
        and ep["backup_call_attempts"] < BACKUP_DAILY_CALLS
        and not ep["local_contact_asked"]
    )

def _row13_condition(ep, ev):
    """Row 13: local contact opted in; inside call window; under daily cap."""
    return (
        ep["has_local_contact"]
        and _inside_call_window(ev["time"])
        and ep["backup_call_attempts"] < BACKUP_DAILY_CALLS
    )

def _row14_condition(ep, ev):
    """Row 14: no local contact, or row 13's conditions fail."""
    return not _row13_condition(ep, ev)

def _first_attempt(ep, ev):
    return ep["backup_call_attempts"] <= 1

def _second_attempt(ep, ev):
    return ep["backup_call_attempts"] > 1

def _key_1(ep, ev):
    return ev["payload"].get("key") == "1"

def _key_2_or_other(ep, ev):
    return ev["payload"].get("key") != "1"

def _callback_key_1(ep, ev):
    return ev["payload"].get("key") == "1"

def _callback_key_2(ep, ev):
    return ev["payload"].get("key") == "2"

def _callback_key_3(ep, ev):
    return ev["payload"].get("key") == "3"

def _callback_other(ep, ev):
    return ev["payload"].get("key") not in ("1", "2", "3")

def _reason_clear(ep, ev):
    """Row 23: reason is empty, no_reply, or unclear."""
    return ep["reason"] in ("", "no_reply", "unclear")

def _reason_serious(ep, ev):
    """Row 23a: reason is ac, help, or a backup_ reason."""
    return ep["reason"] in ("ac", "help", "backup_says_help", "door_no_answer", "backup_no_report")

def _reply_urgent_in_open(ep, ev):
    """Row 30: 2, 3 or unclear reply in any open state."""
    r = ev["payload"].get("reply")
    return r in ("2", "3") or (r is not None and r not in ("1", "2", "3", ""))

def _pharmacist_ok(ep, ev):
    return ev["payload"].get("outcome") == "ok"

def _pharmacist_other(ep, ev):
    return ev["payload"].get("outcome") != "ok"

def _non_backup_state(ep, ev):
    return ep["state"] in ("AWAITING_ELDER", "PRIMARY_ALERTED", "NEEDS_PERSON")

def _backup_state(ep, ev):
    return ep["state"] in ("BACKUP_CALLING", "BACKUP_CHECKING")

def _callback_no_pickup_first(ep, ev):
    return ep["backup_call_attempts"] <= 1

def _callback_other_or_second_no_pickup(ep, ev):
    # This row handles: any other key, or not picked up on the second attempt.
    # In the engine we model "callback_no_pickup second attempt" and
    # "callback_key with other key" both leading here.
    # For the state table we match anything that wasn't handled above.
    return True


# Row 6 / 9 / 13 guardrail block: no primary → returns no "tell primary" action
def _row6_no_primary_local_blocked(ep, ev):
    return not ep["has_primary"] and ep["has_local_contact"] and not _inside_window_under_cap(ep, ev)

def _row9_no_primary_local_blocked(ep, ev):
    return not ep["has_primary"] and ep["has_local_contact"] and not _inside_window_under_cap(ep, ev)

# ---------------------------------------------------------------------------
# ROWS — 35 entries (§8.3)
# ---------------------------------------------------------------------------

ROWS = [
    # Row 1: SCHEDULED + checkin_due + inside call window + under elder daily cap
    {
        "row": 1,
        "state": "SCHEDULED",
        "event": "checkin_due",
        "condition": lambda ep, ev: (
            _inside_call_window(ev["time"])
            and ep["elder_contacts_today"] < ELDER_DAILY_CONTACTS
        ),
        "action_names": ["send_checkin"],
        "next_state": "AWAITING_ELDER",
        "set_reason": None,
        "closed_by": None,
        "_elder_contact": True,   # increment elder_contacts_today
    },

    # Row 2: AWAITING_ELDER + reply 1 → CONFIRMED by self
    {
        "row": 2,
        "state": "AWAITING_ELDER",
        "event": "elder_reply",
        "condition": _reply_1,
        "action_names": ["tell_primary"],
        "next_state": "CONFIRMED",
        "set_reason": None,
        "closed_by": "self",
    },

    # Row 3: AWAITING_ELDER + reply 2 + has primary
    {
        "row": 3,
        "state": "AWAITING_ELDER",
        "event": "elder_reply",
        "condition": _reply_2_has_primary,
        "action_names": ["auto_reply_211", "urgent_alert_primary", "start_primary_timer"],
        "next_state": "PRIMARY_ALERTED",
        "set_reason": "ac",
        "closed_by": None,
    },

    # Row 4: AWAITING_ELDER + reply 3 + has primary
    {
        "row": 4,
        "state": "AWAITING_ELDER",
        "event": "elder_reply",
        "condition": _reply_3_has_primary,
        "action_names": ["auto_reply_911", "urgent_alert_primary", "start_primary_timer"],
        "next_state": "PRIMARY_ALERTED",
        "set_reason": "help",
        "closed_by": None,
    },

    # Row 5: AWAITING_ELDER + unclear reply + has primary
    {
        "row": 5,
        "state": "AWAITING_ELDER",
        "event": "elder_reply",
        "condition": _reply_unclear_has_primary,
        "action_names": ["urgent_alert_primary", "start_primary_timer"],
        "next_state": "PRIMARY_ALERTED",
        "set_reason": "unclear",
        "closed_by": None,
    },

    # Row 6: AWAITING_ELDER + reply 2/3/other + no primary + local opted in
    # (may be blocked by G3/G4 guardrail)
    {
        "row": 6,
        "state": "AWAITING_ELDER",
        "event": "elder_reply",
        "condition": lambda ep, ev: (
            _reply_2_or_3_or_unclear(ep, ev)
            and not ep["has_primary"]
            and ep["has_local_contact"]
        ),
        "action_names": ["auto_reply_and_set_reason", "call_local_contact"],
        "next_state": "BACKUP_CALLING",
        "set_reason": "_from_reply",   # determined at runtime
        "closed_by": None,
        "_backup_call": True,
        "_guardrail_check": True,  # may reroute to NEEDS_PERSON
    },

    # Row 7: AWAITING_ELDER + reply 2/3/other + no primary + no local
    {
        "row": 7,
        "state": "AWAITING_ELDER",
        "event": "elder_reply",
        "condition": lambda ep, ev: (
            _reply_2_or_3_or_unclear(ep, ev)
            and not ep["has_primary"]
            and not ep["has_local_contact"]
        ),
        "action_names": ["auto_reply_and_set_reason"],
        "next_state": "NEEDS_PERSON",
        "set_reason": "_from_reply",
        "closed_by": None,
    },

    # Row 8: AWAITING_ELDER + retry_due + no reply + has primary
    {
        "row": 8,
        "state": "AWAITING_ELDER",
        "event": "retry_due",
        "condition": _has_primary,
        "action_names": ["call_elder", "urgent_alert_primary", "start_primary_timer"],
        "next_state": "PRIMARY_ALERTED",
        "set_reason": "no_reply",
        "closed_by": None,
        "_elder_contact": True,
    },

    # Row 8a: AWAITING_ELDER + retry_due + no reply + no primary
    {
        "row": "8a",
        "state": "AWAITING_ELDER",
        "event": "retry_due",
        "condition": _no_primary,
        "action_names": ["call_elder"],
        "next_state": "AWAITING_ELDER",
        "set_reason": None,
        "closed_by": None,
        "_elder_contact": True,
    },

    # Row 9: AWAITING_ELDER + elder_call_unanswered + no primary + local opted in
    {
        "row": 9,
        "state": "AWAITING_ELDER",
        "event": "elder_call_unanswered",
        "condition": lambda ep, ev: not ep["has_primary"] and ep["has_local_contact"],
        "action_names": ["call_local_contact"],
        "next_state": "BACKUP_CALLING",
        "set_reason": "no_reply",
        "closed_by": None,
        "_backup_call": True,
        "_guardrail_check": True,
    },

    # Row 10: AWAITING_ELDER + elder_call_unanswered + no primary + no local
    {
        "row": 10,
        "state": "AWAITING_ELDER",
        "event": "elder_call_unanswered",
        "condition": lambda ep, ev: not ep["has_primary"] and not ep["has_local_contact"],
        "action_names": [],
        "next_state": "NEEDS_PERSON",
        "set_reason": "no_reply",
        "closed_by": None,
    },

    # Row 11: PRIMARY_ALERTED + primary_tap_reached
    {
        "row": 11,
        "state": "PRIMARY_ALERTED",
        "event": "primary_tap_reached",
        "condition": None,
        "action_names": ["cancel_pending_local", "send_closing_text"],
        "next_state": "CONFIRMED",
        "set_reason": None,
        "closed_by": "family",
    },

    # Row 12: PRIMARY_ALERTED + primary_tap_ask + local opted in + inside window + under cap
    {
        "row": 12,
        "state": "PRIMARY_ALERTED",
        "event": "primary_tap_ask",
        "condition": _row12_condition,
        "action_names": ["call_local_contact_ask"],
        "next_state": "BACKUP_CALLING",
        "set_reason": None,
        "closed_by": None,
        "_backup_call": True,
        "_ask_button_used": True,
    },

    # Row 13: PRIMARY_ALERTED + primary_timeout + local opted in + inside window + under cap
    {
        "row": 13,
        "state": "PRIMARY_ALERTED",
        "event": "primary_timeout",
        "condition": _row13_condition,
        "action_names": ["call_local_contact_auto", "tell_primary_auto"],
        "next_state": "BACKUP_CALLING",
        "set_reason": None,
        "closed_by": None,
        "_backup_call": True,
    },

    # Row 14: PRIMARY_ALERTED + primary_timeout + no local or guardrail blocks
    {
        "row": 14,
        "state": "PRIMARY_ALERTED",
        "event": "primary_timeout",
        "condition": _row14_condition,
        "action_names": ["remind_primary"],
        "next_state": "NEEDS_PERSON",
        "set_reason": None,
        "closed_by": None,
    },

    # Row 15: BACKUP_CALLING + local_key 1
    {
        "row": 15,
        "state": "BACKUP_CALLING",
        "event": "local_key",
        "condition": _key_1,
        "action_names": ["play_thankyou", "tell_primary_agreed", "schedule_callback"],
        "next_state": "BACKUP_CHECKING",
        "set_reason": None,
        "closed_by": None,
        "_pending_backup_call": True,
    },

    # Row 16: BACKUP_CALLING + local_key 2 or other
    {
        "row": 16,
        "state": "BACKUP_CALLING",
        "event": "local_key",
        "condition": _key_2_or_other,
        "action_names": ["tell_primary_cant_go"],
        "next_state": "NEEDS_PERSON",
        "set_reason": None,
        "closed_by": None,
    },

    # Row 17: BACKUP_CALLING + local_no_pickup + first attempt
    {
        "row": 17,
        "state": "BACKUP_CALLING",
        "event": "local_no_pickup",
        "condition": _first_attempt,
        "action_names": ["retry_local_contact"],
        "next_state": "BACKUP_CALLING",
        "set_reason": None,
        "closed_by": None,
        "_backup_call": True,
    },

    # Row 18: BACKUP_CALLING + local_no_pickup + second attempt
    {
        "row": 18,
        "state": "BACKUP_CALLING",
        "event": "local_no_pickup",
        "condition": _second_attempt,
        "action_names": ["tell_primary_not_reached"],
        "next_state": "NEEDS_PERSON",
        "set_reason": None,
        "closed_by": None,
    },

    # Row 19: BACKUP_CHECKING + callback_key 1
    {
        "row": 19,
        "state": "BACKUP_CHECKING",
        "event": "callback_key",
        "condition": _callback_key_1,
        "action_names": ["tell_primary_saw_ok", "close_alert"],
        "next_state": "CONFIRMED",
        "set_reason": None,
        "closed_by": "local_contact",
    },

    # Row 20: BACKUP_CHECKING + callback_key 2
    {
        "row": 20,
        "state": "BACKUP_CHECKING",
        "event": "callback_key",
        "condition": _callback_key_2,
        "action_names": ["play_911_line", "urgent_alert_primary"],
        "next_state": "NEEDS_PERSON",
        "set_reason": "backup_says_help",
        "closed_by": None,
    },

    # Row 21: BACKUP_CHECKING + callback_key 3
    {
        "row": 21,
        "state": "BACKUP_CHECKING",
        "event": "callback_key",
        "condition": _callback_key_3,
        "action_names": ["play_911_line", "urgent_alert_primary"],
        "next_state": "NEEDS_PERSON",
        "set_reason": "door_no_answer",
        "closed_by": None,
    },

    # Row 21a: BACKUP_CHECKING + callback_no_pickup + first attempt
    {
        "row": "21a",
        "state": "BACKUP_CHECKING",
        "event": "callback_no_pickup",
        "condition": _callback_no_pickup_first,
        "action_names": ["retry_callback"],
        "next_state": "BACKUP_CHECKING",
        "set_reason": None,
        "closed_by": None,
        "_backup_call": True,
    },

    # Row 22: BACKUP_CHECKING + callback_key other, or callback_no_pickup second attempt
    # This row covers two event types. We handle them with two separate row entries
    # sharing the same row number.
    {
        "row": 22,
        "state": "BACKUP_CHECKING",
        "event": "callback_key",
        "condition": _callback_other,
        "action_names": ["urgent_alert_primary"],
        "next_state": "NEEDS_PERSON",
        "set_reason": "backup_no_report",
        "closed_by": None,
    },
    {
        "row": "22b",
        "state": "BACKUP_CHECKING",
        "event": "callback_no_pickup",
        "condition": _second_attempt,
        "action_names": ["urgent_alert_primary"],
        "next_state": "NEEDS_PERSON",
        "set_reason": "backup_no_report",
        "closed_by": None,
    },

    # Row 23: Any open state + elder_reply 1 + reason empty/no_reply/unclear
    {
        "row": 23,
        "state": OPEN,
        "event": "elder_reply",
        "condition": lambda ep, ev: _reply_1(ep, ev) and _reason_clear(ep, ev),
        "action_names": ["tell_primary", "cancel_pending_local", "send_closing_text"],
        "next_state": "CONFIRMED",
        "set_reason": None,
        "closed_by": "self",
    },

    # Row 23a: Any open state + elder_reply 1 + reason ac/help/backup_
    {
        "row": "23a",
        "state": OPEN,
        "event": "elder_reply",
        "condition": lambda ep, ev: _reply_1(ep, ev) and _reason_serious(ep, ev),
        "action_names": ["tell_primary_elder_now_ok"],
        "next_state": None,   # unchanged
        "set_reason": None,
        "closed_by": None,
    },

    # Row 24: Any open state + primary_tap_reached
    {
        "row": 24,
        "state": OPEN,
        "event": "primary_tap_reached",
        "condition": None,
        "action_names": ["cancel_pending_local", "send_closing_text"],
        "next_state": "CONFIRMED",
        "set_reason": None,
        "closed_by": "family",
    },

    # Row 25: Any open state + pharmacist_log ok
    {
        "row": 25,
        "state": OPEN,
        "event": "pharmacist_log",
        "condition": _pharmacist_ok,
        "action_names": ["show_entry_to_primary", "cancel_pending_local", "send_closing_text"],
        "next_state": "CONFIRMED",
        "set_reason": None,
        "closed_by": "pharmacist",
    },

    # Row 26: Any open state + pharmacist_log other outcome
    {
        "row": 26,
        "state": OPEN,
        "event": "pharmacist_log",
        "condition": _pharmacist_other,
        "action_names": ["add_to_timeline"],
        "next_state": None,   # unchanged
        "set_reason": None,
        "closed_by": None,
    },

    # Row 27: AWAITING_ELDER/PRIMARY_ALERTED/NEEDS_PERSON + window_closes
    {
        "row": 27,
        "state": ["AWAITING_ELDER", "PRIMARY_ALERTED", "NEEDS_PERSON"],
        "event": "window_closes",
        "condition": _non_backup_state,
        "action_names": ["flag_unresolved_today"],
        "next_state": "NEEDS_PERSON",
        "set_reason": None,
        "closed_by": None,
    },

    # Row 27a: BACKUP_CALLING/BACKUP_CHECKING + window_closes
    {
        "row": "27a",
        "state": ["BACKUP_CALLING", "BACKUP_CHECKING"],
        "event": "window_closes",
        "condition": _backup_state,
        "action_names": ["note_window_closed_in_flight"],
        "next_state": None,   # unchanged
        "set_reason": None,
        "closed_by": None,
    },

    # Row 28: Any open state + day_ends or heatrisk_below_3
    {
        "row": 28,
        "state": OPEN,
        "event": "day_ends",
        "condition": None,
        "action_names": ["expire_episode"],
        "next_state": "EXPIRED",
        "set_reason": None,
        "closed_by": None,
    },
    {
        "row": "28b",
        "state": OPEN,
        "event": "heatrisk_below_3",
        "condition": None,
        "action_names": ["expire_episode"],
        "next_state": "EXPIRED",
        "set_reason": None,
        "closed_by": None,
    },

    # Row 29: Duplicate event (handled in step() before row lookup)
    # (sentinel; also handled by idempotency check)
    {
        "row": 29,
        "state": OPEN,
        "event": "__duplicate__",
        "condition": None,
        "action_names": [],
        "next_state": None,
        "set_reason": None,
        "closed_by": None,
    },

    # Row 30: PRIMARY_ALERTED/BACKUP_CALLING/BACKUP_CHECKING/NEEDS_PERSON +
    #         elder_reply 2/3/unclear
    {
        "row": 30,
        "state": ["PRIMARY_ALERTED", "BACKUP_CALLING", "BACKUP_CHECKING", "NEEDS_PERSON"],
        "event": "elder_reply",
        "condition": _reply_urgent_in_open,
        "action_names": ["auto_reply_and_set_reason", "tell_primary"],
        "next_state": None,   # unchanged
        "set_reason": "_from_reply",
        "closed_by": None,
    },

    # Row 31: CONFIRMED + elder_reply 2/3/unclear → reopen and handle as rows 3–7
    {
        "row": 31,
        "state": "CONFIRMED",
        "event": "elder_reply",
        "condition": _reply_urgent_in_open,
        "action_names": [],          # actions are produced by rows 3–7 sub-dispatch
        "next_state": None,          # state is set by sub-dispatch
        "set_reason": None,          # reason is set by sub-dispatch
        "closed_by": None,
        "_reopen_as_awaiting": True, # handled specially in step()
    },
]


# ---------------------------------------------------------------------------
# Expand OPEN sentinels
# ---------------------------------------------------------------------------

def _expand_rows(rows):
    """Expand any row whose state == OPEN to one row per open state,
    keeping list order. Rows with state as a list are also expanded."""
    expanded = []
    for row in rows:
        s = row["state"]
        if s == OPEN:
            for state in sorted(OPEN_STATE_VALUES):
                r = dict(row)
                r["state"] = state
                expanded.append(r)
        elif isinstance(s, list):
            for state in s:
                r = dict(row)
                r["state"] = state
                expanded.append(r)
        else:
            expanded.append(row)
    return expanded


_EXPANDED_ROWS = _expand_rows(ROWS)


# ---------------------------------------------------------------------------
# Reason derivation from reply
# ---------------------------------------------------------------------------

def _reason_from_reply(reply: str) -> str:
    if reply == "2":
        return "ac"
    if reply == "3":
        return "help"
    return "unclear"


# ---------------------------------------------------------------------------
# Guardrail block helper (G3/G4 for rows 6, 9, 13)
# ---------------------------------------------------------------------------

def _guardrail_blocked(ep, ev) -> bool:
    """Return True if the call window or daily cap blocks the call to the local contact."""
    return (
        not _inside_call_window(ev["time"])
        or ep["backup_call_attempts"] >= BACKUP_DAILY_CALLS
    )


# ---------------------------------------------------------------------------
# step()
# ---------------------------------------------------------------------------

def step(episode: dict, event: dict) -> tuple:
    """
    Pure function: (episode, actions) = step(episode, event).

    No I/O, no side effects. The caller owns the episode and executes actions.
    """
    ep = copy.deepcopy(episode)
    ev = event  # read-only

    # G9 / row 29: duplicate event → no change
    if ev["id"] in ep["event_ids_seen"]:
        return ep, []

    # Append event to timeline
    ep["timeline"].append({"time": ev["time"], "type": "event", "name": ev["name"],
                            "payload": ev.get("payload", {})})

    # Find first matching row
    matched_row = None
    for row in _EXPANDED_ROWS:
        if row["state"] != ep["state"]:
            continue
        if row["event"] != ev["name"]:
            continue
        cond = row.get("condition")
        if cond is not None and not cond(ep, ev):
            continue
        matched_row = row
        break

    if matched_row is None:
        # G1: no matching row → no action, no state change; logged in timeline already
        ep["timeline"][-1]["note"] = "no matching row"
        ep["event_ids_seen"].append(ev["id"])
        return ep, []

    row = matched_row
    actions = []

    # ---------------------------------------------------------------------------
    # Guardrail block for rows 6, 9, 13 (G3/G4)
    # ---------------------------------------------------------------------------
    if row.get("_guardrail_check") and _guardrail_blocked(ep, ev):
        # Reroute to NEEDS_PERSON; set reason from reply if applicable
        reply = ev["payload"].get("reply", "")
        if reply:
            ep["reason"] = _reason_from_reply(reply)
        elif "set_reason" in row and row["set_reason"] not in (None, "_from_reply"):
            ep["reason"] = row["set_reason"]
        ep["state"] = "NEEDS_PERSON"
        # Tell primary if there is one (G-03: when no primary, action list is empty)
        if ep["has_primary"]:
            actions.append(_make_action("tell_primary", recipient="primary",
                                        template_key="tell_primary"))
        ep["event_ids_seen"].append(ev["id"])
        ep["timeline"].append({"time": ev["time"], "type": "action",
                                "name": "guardrail_block", "note": "G3/G4"})
        return ep, actions

    # ---------------------------------------------------------------------------
    # Build action list
    # ---------------------------------------------------------------------------
    for action_name in row.get("action_names", []):

        # --- tell_primary variants ---
        if action_name == "tell_primary":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary", recipient="primary",
                                            template_key="tell_primary"))

        elif action_name == "tell_primary_agreed":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary_agreed", recipient="primary",
                                            template_key="caregiver_agreed"))

        elif action_name == "tell_primary_auto":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary_auto", recipient="primary",
                                            template_key="caregiver_auto_request"))

        elif action_name == "tell_primary_cant_go":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary_cant_go", recipient="primary",
                                            template_key="caregiver_cant_go"))

        elif action_name == "tell_primary_saw_ok":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary_saw_ok", recipient="primary",
                                            template_key="caregiver_saw_ok"))

        elif action_name == "tell_primary_not_reached":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary_not_reached", recipient="primary",
                                            template_key="caregiver_not_reached"))

        elif action_name == "tell_primary_elder_now_ok":
            if ep["has_primary"]:
                actions.append(_make_action("tell_primary_elder_now_ok", recipient="primary",
                                            template_key="caregiver_elder_now_ok"))

        elif action_name == "remind_primary":
            if ep["has_primary"]:
                actions.append(_make_action("remind_primary", recipient="primary",
                                            template_key="remind_primary"))

        # --- elder actions ---
        elif action_name == "send_checkin":
            actions.append(_make_action("send_checkin", recipient="elder",
                                        template_key="checkin"))

        elif action_name == "call_elder":
            actions.append(_make_action("call_elder", recipient="elder",
                                        template_key="voice_call"))

        elif action_name == "auto_reply_211":
            if ep["has_primary"]:
                actions.append(_make_action("auto_reply_211", recipient="elder",
                                            template_key="auto_reply_2"))
            else:
                actions.append(_make_action("auto_reply_211", recipient="elder",
                                            template_key="auto_reply_2_no_primary"))

        elif action_name == "auto_reply_911":
            if ep["has_primary"]:
                actions.append(_make_action("auto_reply_911", recipient="elder",
                                            template_key="auto_reply_3"))
            else:
                actions.append(_make_action("auto_reply_911", recipient="elder",
                                            template_key="auto_reply_3_no_primary"))

        elif action_name == "auto_reply_and_set_reason":
            reply = ev["payload"].get("reply", "")
            if reply == "2":
                if ep["has_primary"]:
                    actions.append(_make_action("auto_reply_211", recipient="elder",
                                                template_key="auto_reply_2"))
                else:
                    actions.append(_make_action("auto_reply_211", recipient="elder",
                                                template_key="auto_reply_2_no_primary"))
            elif reply == "3":
                if ep["has_primary"]:
                    actions.append(_make_action("auto_reply_911", recipient="elder",
                                                template_key="auto_reply_3"))
                else:
                    actions.append(_make_action("auto_reply_911", recipient="elder",
                                                template_key="auto_reply_3_no_primary"))

        # --- alert actions ---
        elif action_name == "urgent_alert_primary":
            if ep["has_primary"]:
                actions.append(_make_action("urgent_alert_primary", recipient="primary",
                                            template_key="urgent_alert_primary"))

        elif action_name == "start_primary_timer":
            actions.append(_make_action("start_primary_timer", recipient="primary",
                                        template_key="start_primary_timer"))

        # --- local contact actions ---
        elif action_name in ("call_local_contact", "call_local_contact_ask",
                              "call_local_contact_auto"):
            actions.append(_make_action(action_name, recipient="local_contact",
                                        template_key="local_request_call"))
            ep["backup_call_attempts"] += 1
            ep["local_contact_asked"] = True

        elif action_name == "retry_local_contact":
            actions.append(_make_action("retry_local_contact", recipient="local_contact",
                                        template_key="local_request_call",
                                        schedule_in_minutes=10))
            ep["backup_call_attempts"] += 1

        elif action_name == "play_thankyou":
            actions.append(_make_action("play_thankyou", recipient="local_contact",
                                        template_key="local_after_1"))

        elif action_name == "schedule_callback":
            actions.append(_make_action("schedule_callback", recipient="local_contact",
                                        template_key="local_callback",
                                        schedule_in_minutes=20))

        elif action_name == "retry_callback":
            actions.append(_make_action("retry_callback", recipient="local_contact",
                                        template_key="local_callback",
                                        schedule_in_minutes=10))
            ep["backup_call_attempts"] += 1

        elif action_name == "play_911_line":
            cb_key = ev["payload"].get("key")
            if cb_key == "3":
                tk = "local_callback_3" if ep["has_primary"] else "local_callback_3_no_primary"
            else:
                tk = "local_callback_2" if ep["has_primary"] else "local_callback_2_no_primary"
            actions.append(_make_action("play_911_line", recipient="local_contact",
                                        template_key=tk))

        # --- close / cancel actions ---
        elif action_name == "close_alert":
            pass  # state transition handles this

        elif action_name == "cancel_pending_local":
            if ep["local_contact_asked"]:
                actions.append(_make_action("cancel_pending_local", recipient="local_contact",
                                            template_key="cancel_pending_local"))

        elif action_name == "send_closing_text":
            if ep["local_contact_asked"]:
                actions.append(_make_action("send_closing_text", recipient="local_contact",
                                            template_key="local_closing"))

        elif action_name == "show_entry_to_primary":
            if ep["has_primary"]:
                actions.append(_make_action("show_entry_to_primary", recipient="primary",
                                            template_key="show_entry_to_primary"))

        elif action_name == "flag_unresolved_today":
            actions.append(_make_action("flag_unresolved_today", recipient="primary",
                                        template_key="flag_unresolved_today"))

        elif action_name == "note_window_closed_in_flight":
            actions.append(_make_action("note_window_closed_in_flight", recipient="primary",
                                        template_key="note_window_closed_in_flight"))

        elif action_name == "expire_episode":
            actions.append(_make_action("expire_episode", recipient="primary",
                                        template_key="expire_episode"))

        elif action_name == "add_to_timeline":
            actions.append(_make_action("add_to_timeline", recipient="primary",
                                        template_key="add_to_timeline"))

        elif action_name == "remind_primary":
            if ep["has_primary"]:
                actions.append(_make_action("remind_primary", recipient="primary",
                                            template_key="remind_primary"))

        # Fallback: pass through any action not explicitly handled above
        else:
            actions.append(_make_action(action_name))

    # ---------------------------------------------------------------------------
    # Apply reason
    # ---------------------------------------------------------------------------
    if row.get("set_reason") == "_from_reply":
        reply = ev["payload"].get("reply", "")
        ep["reason"] = _reason_from_reply(reply)
    elif row.get("set_reason") is not None:
        ep["reason"] = row["set_reason"]

    # ---------------------------------------------------------------------------
    # Row 31 special: reopen episode and handle as rows 3–7
    # ---------------------------------------------------------------------------
    if row.get("_reopen_as_awaiting"):
        # Clear the confirmed status, pretend we are in AWAITING_ELDER,
        # then run step() again so rows 3–7 fire naturally.
        ep["state"] = "AWAITING_ELDER"
        ep["closed_by"] = None
        # Use a synthetic event id so the re-entry does not hit the dup guard.
        synthetic_ev = dict(ev, id=ev["id"] + "__reopen31")
        # Remove the original event id we just added so the inner step records it cleanly.
        ep["event_ids_seen"].remove(ev["id"] + "__reopen31") if (ev["id"] + "__reopen31") in ep["event_ids_seen"] else None
        ep2, inner_actions = step(ep, synthetic_ev)
        # Merge inner result back; replace the outer actions list entirely.
        actions = inner_actions
        ep = ep2
        # Remove the synthetic id; keep only the real one (already in event_ids_seen from above).
        if (ev["id"] + "__reopen31") in ep["event_ids_seen"]:
            ep["event_ids_seen"].remove(ev["id"] + "__reopen31")
        ep["event_ids_seen"].append(ev["id"])
        return ep, actions
    elif row.get("next_state") is not None:
        ep["state"] = row["next_state"]
        if row.get("closed_by"):
            ep["closed_by"] = row["closed_by"]

    # ---------------------------------------------------------------------------
    # Flags
    # ---------------------------------------------------------------------------
    if row.get("_elder_contact"):
        ep["elder_contacts_today"] += 1

    if row.get("_ask_button_used"):
        ep["ask_button_used"] = True

    if row.get("_pending_backup_call"):
        ep["pending_backup_call"] = True

    # ---------------------------------------------------------------------------
    # Idempotency: record event id
    # ---------------------------------------------------------------------------
    ep["event_ids_seen"].append(ev["id"])

    # Append actions to timeline
    for action in actions:
        ep["timeline"].append({"time": ev["time"], "type": "action",
                                "name": action["name"]})

    return ep, actions
