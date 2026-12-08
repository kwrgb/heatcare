"""
Shared pytest fixtures for HeatCare M0 tests.
"""

import pytest


def make_episode(
    person_id="rosa",
    date="2026-07-09",
    has_primary=True,
    has_local_contact=True,
    channel="text",
    state="SCHEDULED",
    reason="",
    closed_by=None,
    backup_call_attempts=0,
    elder_contacts_today=0,
    primary_timer_started_at=None,
    backup_timer_started_at=None,
    pending_backup_call=False,
    ask_button_used=False,
    local_contact_asked=False,
    names=None,
    medicines_on_file=None,
    has_fluid_limit=False,
    inside_call_window=True,
    event_ids_seen=None,
    timeline=None,
):
    """Factory for episode dicts."""
    if names is None:
        if person_id == "walter":
            names = {
                "elder": "Walter",
                "primary": None,
                "contact": "Alex",
                "pronoun": "he",
                "possessive": "his",
            }
        else:
            names = {
                "elder": "Rosa",
                "primary": "Dana",
                "contact": "Elena",
                "pronoun": "she",
                "possessive": "her",
            }
    return {
        "person_id": person_id,
        "date": date,
        "has_primary": has_primary,
        "has_local_contact": has_local_contact,
        "channel": channel,
        "state": state,
        "reason": reason,
        "closed_by": closed_by,
        "backup_call_attempts": backup_call_attempts,
        "elder_contacts_today": elder_contacts_today,
        "primary_timer_started_at": primary_timer_started_at,
        "backup_timer_started_at": backup_timer_started_at,
        "pending_backup_call": pending_backup_call,
        "ask_button_used": ask_button_used,
        "local_contact_asked": local_contact_asked,
        "names": names,
        "medicines_on_file": medicines_on_file or [],
        "has_fluid_limit": has_fluid_limit,
        "inside_call_window": inside_call_window,
        "event_ids_seen": event_ids_seen if event_ids_seen is not None else [],
        "timeline": timeline if timeline is not None else [],
    }


def make_event(name, payload=None, event_id=None, time="2026-07-09T10:00:00"):
    """Factory for event dicts."""
    import uuid
    return {
        "id": event_id or str(uuid.uuid4()),
        "name": name,
        "time": time,
        "payload": payload or {},
    }
