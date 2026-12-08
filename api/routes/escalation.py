"""
api/routes/escalation.py — POST /api/escalation/step (§8, §14.1).

A stateless wrapper around the engine: the caller sends an episode and one
event, and gets back the new episode and the actions. The engine decides
everything; this route only adds, to each action, the fixed text a person would
see or hear, rendered from escalation/templates.py. No text is generated.
"""

import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from escalation import templates
from escalation.constants import BACKUP_CALLBACK, State
from escalation.engine import step
from escalation.privacy import privacy_check
from scenario.data import ALERT_HEADLINES, ALERT_TEMPLATES, CONFIRMED_SELF

router = APIRouter()

_STATES = {s.value for s in State}
_EPISODE_KEYS = (
    "person_id", "date", "has_primary", "has_local_contact", "channel", "state", "reason",
    "closed_by", "backup_call_attempts", "elder_contacts_today", "pending_backup_call",
    "ask_button_used", "local_contact_asked", "names", "medicines_on_file", "has_fluid_limit",
    "inside_call_window", "event_ids_seen", "timeline",
)
_REASON_KEYS = {"no_reply": "reason_no_reply", "ac": "reason_ac",
                "help": "reason_help_or_unclear", "unclear": "reason_help_or_unclear"}


class StepBody(BaseModel):
    episode: dict
    event: dict


def _clock(moment: datetime.datetime) -> str:
    return moment.strftime("%H:%M")


def action_text(action: dict, before: dict, after: dict, event: dict) -> str | None:
    """The fixed text for one action, or None when the action carries no message."""
    key = action.get("template_key")
    name = action.get("name")
    at = datetime.datetime.fromisoformat(event["time"])
    if name == "tell_primary" and after.get("closed_by") == "self":
        return CONFIRMED_SELF.format(time=_clock(at))
    if name == "urgent_alert_primary" and after.get("reason") in ALERT_TEMPLATES:
        return templates.render(ALERT_TEMPLATES[after["reason"]], after)
    if name == "urgent_alert_primary":
        headline = ALERT_HEADLINES.get(after.get("reason"))
        if after.get("reason") == "unclear":
            headline = f'{headline} "{str(event.get("payload", {}).get("reply", ""))[:120]}"'
        return headline
    if name in ("send_checkin", "call_elder") and (after.get("channel") == "voice" or name == "call_elder"):
        return templates.render("voice_call", after)
    if key == "local_request_call":
        if before.get("has_primary"):
            who = "who_caregiver_asked" if name == "call_local_contact_ask" else "who_automatic_family"
        else:
            who = "who_no_family"
        return templates.render_local_request(who, _REASON_KEYS.get(after.get("reason"), "reason_help_or_unclear"), after)
    if key == "caregiver_agreed":
        return templates.render(key, after, time=_clock(at + BACKUP_CALLBACK))
    if key == "caregiver_saw_ok":
        return templates.render(key, after, time=_clock(at))
    try:
        return templates.render(key, after)
    except (ValueError, KeyError):
        return None             # an action with no message (a timer, for example)


def run_step(episode: dict, event: dict) -> dict:
    new_episode, actions = step(episode, event)
    names = new_episode.get("names", {})
    out = []
    for action in actions:
        text = action_text(action, episode, new_episode, event)
        if text is not None and action.get("recipient") == "local_contact":
            # G8 and §8.6: nothing reaches a local contact unless it passes the privacy check.
            if not privacy_check(text, names.get("elder") or "", names.get("contact") or "",
                                 new_episode.get("medicines_on_file", [])):
                raise HTTPException(status_code=500, detail="A message to the local contact failed the privacy check")
        out.append({**action, "text": text})
    return {"episode": new_episode, "actions": out}


@router.post("/api/escalation/step")
def escalation_step(body: StepBody) -> dict:
    episode, event = body.episode, body.event
    missing = [key for key in _EPISODE_KEYS if key not in episode]
    if missing or episode.get("state") not in _STATES or not isinstance(episode.get("names"), dict):
        raise HTTPException(status_code=422, detail="The episode is not in the engine's shape")
    if not (isinstance(event.get("id"), str) and event["id"] and isinstance(event.get("name"), str)):
        raise HTTPException(status_code=422, detail="An event needs an id and a name")
    try:
        datetime.datetime.fromisoformat(event.get("time"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="An event needs a time in ISO format")
    if not isinstance(event.get("payload", {}), dict):
        raise HTTPException(status_code=422, detail="The event payload must be an object")
    event = {**event, "payload": event.get("payload", {})}
    return run_step(episode, event)
