"""
api/demo_session.py — One demo session, held in memory (PLAN-Interactive, slice B).

The interactive demo has several screens (the stage, Dana's phone app, the
pharmacy view) that must show the same story. This module holds that story:
a simulated clock, the setup, the plan, Rosa's and Walter's episodes, what each
person has received, and what is due next.

It decides nothing about escalation. Every check-in event goes through the M0
engine (escalation/engine.py, by way of run_step), and every message text comes
from escalation/templates.py or scenario/data.py. Moving the clock fires what is
due, in time order: the forecast alerts, the 10:00 check-in, the 12:00 retry and
the engine's own timers. So every branch the engine knows can be played.

One session per server process. It is a demo: nothing is stored on disk.
"""

import copy
import datetime
import os
import threading
import time

from fastapi import HTTPException

from api.routes.escalation import run_step
from api.routes.explain import clean_names, run_explain
from api.routes.plan import PlanBody, build_context, run_plan
from api.routes.recognize import MAX_FILES, run_recognize
from api.settings import ROOT
from escalation import templates
from escalation.constants import PRIMARY_TIMEOUT
from escalation.privacy import privacy_check
from scenario import data

RING = datetime.timedelta(minutes=2)          # how long a simulated call rings before it counts as not answered
_MONDAY = datetime.date.fromisoformat(data.DATE) - datetime.timedelta(days=3)
_DAYS = [d["day"] for d in data.FORECAST]
_OPEN = ("AWAITING_ELDER", "PRIMARY_ALERTED", "BACKUP_CALLING", "BACKUP_CHECKING", "NEEDS_PERSON")
_GOOD_NEWS = ("tell_primary", "tell_primary_saw_ok", "tell_primary_elder_now_ok")

# What the clock fires by itself, in the fixed scenario (§11.1). Check-ins are modelled for Thursday only.
_SCHEDULE = [("Tue", "06:00", "level2_alert"), ("Tue", "09:00", "rx_review"), ("Thu", "06:00", "plan"), ("Thu", "10:00", "checkin"),
             ("Thu", "12:00", "retry"), ("Thu", "20:00", "window_closes"), ("Thu", "23:59", "day_ends")]
# Thursday is the peak and the last day of the story: nothing is scheduled after it, and the clock stops at its end.


def _at(day: str, clock: str) -> datetime.datetime:
    date = _MONDAY + datetime.timedelta(days=_DAYS.index(day))
    return datetime.datetime.combine(date, datetime.time.fromisoformat(clock))


def _day(moment: datetime.datetime) -> str:
    index = (moment.date() - _MONDAY).days
    return _DAYS[min(max(index, 0), len(_DAYS) - 1)]


def _conflict(detail: str):
    return HTTPException(status_code=409, detail=detail)


class DemoSession:
    def __init__(self, app):
        self.app = app
        self.lock = threading.RLock()
        self.runs = 0
        self.reset()

    # -- state ---------------------------------------------------------------------------

    def reset(self) -> dict:
        with self.lock:
            self.runs += 1
            self.version = getattr(self, "version", 0) + 1
            self.seq = 0
            self.now = _at("Mon", "09:00")
            self.setup = {"permission": False, "medicines": [], "recognize_source": None, "names": [],
                          "explain": None, "answered": False, "elder_opted_in": False,
                          "contact_opted_in": False, "contact_declined": False, "done": False,
                          "quick": False, "has_key": data.KEY["default"]}
            self.plan = None
            self.plan_expired = False
            self.source = None
            self.episodes = {"rosa": data.initial_episode("rosa"), "walter": data.initial_episode("walter")}
            self.feeds = {"dana": [], "rosa": [], "elena": [], "walter": [], "pharmacy": []}
            self.pending = {}                   # "optin", "elena", "walter": something a person can answer now
            self.timers = []                    # the engine's own timers and scheduled calls
            self.fired = set()                  # schedule entries already run
            self.request_text = None            # the request call to the local contact, reused for a second attempt
            self.photos = []                    # the bytes of each photo, in the order of setup["medicines"]; never in the state
            self.happened = []                  # what the clock fired, with its label, for the day's timeline
            self.called_911 = None              # when Elena called 911 herself (a person's action, shown on the stage)
            # What people did after the engine's last word. None of it is an engine event or a HeatCare message:
            # Dana's own unanswered call, the help she arranged, the police a person asked, the pharmacy's silence.
            self.extra = {"dana_called": None, "arranged": None, "police": {}, "rx_silent": None,
                          "rx_arranged": {}, "walter_retry": None, "walter_run": 0,
                          # Walter said he needs help: on the same call he can be put through to 911 (he chooses)
                          "walter_offer": False, "walter_911": None, "rx_review": None,
                          # the numbers Dana called from the card with places: {"pharmacy": "10:17", "place": "ride"}
                          "calls": {}}
            self.history = []                   # snapshots before each step, for Undo (a presenter's tool, not the product's)
            self.checkpoint = None              # the story right after Thursday's check-in went out: "Try another path"
            self.replays = 0
            return self.state()

    # -- undo: every step (an action, a clock move, photos) first saves the story as it was --------------------------

    _STORY = ("seq", "now", "setup", "plan", "plan_expired", "source", "episodes", "feeds", "pending", "timers",
              "fired", "request_text", "happened", "called_911", "extra")
    _HISTORY_MAX = 80

    def _save(self):
        snap = {k: copy.deepcopy(getattr(self, k)) for k in self._STORY}
        snap["photos"] = list(self.photos)
        self.history.append(snap)
        del self.history[:-self._HISTORY_MAX]

    def undo(self) -> dict:
        with self.lock:
            if not self.history:
                raise _conflict("Nothing to undo.")
            snap = self.history.pop()
            for k, v in snap.items():
                setattr(self, k, v)
            self._changed()
            return self.state()

    def state(self) -> dict:
        with self.lock:
            rosa, walter = self.episodes["rosa"], self.episodes["walter"]
            today = data.FORECAST[_DAYS.index(_day(self.now))]
            return {
                "version": self.version, "run": self.runs, "replay": self.replays,
                "now": self.now.isoformat(), "day": today["day"], "time": self.now.strftime("%H:%M"),
                "forecast_today": dict(today),
                "source": self.source, "provider": self.app.state.provider.name,
                "setup": self.setup, "plan": self.plan, "plan_expired": self.plan_expired,
                "episodes": self.episodes, "feeds": self.feeds, "pending": self.pending,
                "can": {
                    "dana_ask": rosa["state"] == "PRIMARY_ALERTED" and rosa["has_local_contact"]
                                and not rosa["local_contact_asked"],
                    "dana_reached": rosa["state"] in _OPEN,
                    "pharmacist_log": [who for who, ep in self.episodes.items() if ep["state"] in _OPEN],
                },
                "next_due": self._next_due(),
                "dana_next": self._dana_next(),
                "scene": self._scene(),
                "dana_choice": self._dana_choice(),
                "rosa_silent": self._rosa_silent(),
                "last_net": self._last_net(),
                "outcome": self._ending(self._outcome()),
                "walter_outcome": self._walter_outcome(),
                "beat": self._beat(),
                "closing": self._closing(),
                "referral": self._referral(),
                "summary": self._summary(),
                "rx_step": self._rx_step(),
                "rx_told": self._rx_told(),
                "walter_run": self.extra["walter_run"],
                "walter_offer": self.extra.get("walter_offer", False), "walter_911": self.extra.get("walter_911"),
                "rx_review": self.extra.get("rx_review"),
                "can_replay": self.checkpoint is not None,
                "today": self._today(),
                "can_undo": bool(self.history),
                **self._focus(),
                "roster": data.roster(rosa, walter, as_of=f"{today['day']} {self.now.strftime('%H:%M')}", more=self._roster_more()),
            }

    def _focus(self) -> dict:
        """Who can act now, and one fixed sentence about each: the stage brings these people forward."""
        setup, rosa, walter = self.setup, self.episodes["rosa"], self.episodes["walter"]
        who = []
        review = self.extra.get("rx_review")
        if review and review["state"] == "open":              # before the heat: the pharmacist reviews HeatCare's notes
            who.append(("pharmacy", "rx_review"))
        if not setup["done"]:
            optin = self.pending.get("optin")
            who.append(("rosa", "optin_rosa") if optin == "rosa" else ("elena", "optin_elena") if optin == "elena" else ("dana", "setup"))
        if "elena" in self.pending:
            call = self.pending["elena"]["call"]
            if call == "request" and not rosa.get("ask_button_used"):
                call = "request_auto"                                    # nobody asked: the 30 minutes ran out
            who.append(("elena", f"elena_{self.pending['elena']['call']}_again" if self.pending["elena"].get("again") else f"elena_{call}"))
        # Rosa's street first, then Walter's: the stage tells one street's story at a time (it starts on Rosa's)
        if rosa["state"] == "AWAITING_ELDER":
            who.append(("rosa", "rosa"))
        told = rosa["state"] == "NEEDS_PERSON" and (self._rx_log("rosa") or self.called_911 or self.extra["rx_silent"])   # the pharmacy had its turn, or Elena called 911
        if rosa["state"] == "PRIMARY_ALERTED":
            who.append(("dana", "dana"))
        elif rosa["state"] == "NEEDS_PERSON" and not told:
            reason = rosa.get("reason")
            who.append(("dana", "dana_help" if reason == "backup_says_help" else "dana_door" if reason == "door_no_answer" else "dana_last"))
        referral, summary = self._referral(), self._summary()
        if referral and not referral["done"]:                 # places to call: it closes when Dana says help is arranged
            who.append(("dana", f"referral_{referral['kind']}"))
        elif summary and not summary["done"]:                 # the last rung: the number for Mesa police, and what to say
            who.append(("dana", f"summary_{summary['why']}"))
        if "walter" in self.pending:
            who.append(("walter", "walter_again" if self.pending["walter"].get("again") else "walter"))
        if self.extra.get("walter_offer"):                   # he needs help: 911 now, on the same call, if he chooses
            who.append(("walter", "walter_offer"))
        step = self._rx_step()
        if step:                                              # the pharmacist arranges help for Walter, or asks police
            who.append(("pharmacy", f"rx_{step['kind']}"))
        elif (walter["state"] == "NEEDS_PERSON" and not self._walter_end() and not self.extra.get("walter_offer")) or (rosa["state"] == "NEEDS_PERSON" and not rosa["has_primary"]):
            said = walter.get("reason") if walter["state"] == "NEEDS_PERSON" else None      # what Walter himself answered
            who.append(("pharmacy", f"pharmacy_{said}" if said in ("ac", "help") else "pharmacy"))
        # each line with whose street it belongs to, so the stage can tell one street's story at a time
        hints = [(person, data.HINTS[key]) for person, key in who]
        for n, (person, key) in enumerate(who):               # a second call says when the first one was, and how long ago
            if key.endswith("_again"):
                hints[n] = (person, data.HINTS[key].format(**{k: self.pending[person]["again"][k] for k in ("time", "gap")}))
        called = self.extra["dana_called"]
        if called and who and who[0] == ("dana", "dana"):     # she tried her mom herself: said, with what HeatCare does about it
            hints[0:1] = [("dana", data.HINTS["dana_called"].format(time=called)), ("dana", data.HINTS["dana_called_tip"])]
        timer = lambda kind: next((t for t in self.timers if t["who"] == "rosa" and t["kind"] == kind), None)
        clock = lambda t: datetime.datetime.fromisoformat(t["at"]).strftime("%H:%M")
        callback, again = timer("callback"), timer("request_retry")
        if not any(person in ("rosa", "dana", "elena") for person, _key in who):
            # Rosa's story comes first, and says what happens next, so nobody thinks it stopped
            if callback:                               # Elena is at the door (and may have missed the first call back)
                going = "elena_going_key" if self._has_key() else "elena_going"
                hints.insert(0, ("rosa", data.HINTS["elena_callback_retry" if callback.get("retry") else going].format(time=clock(callback))))
            elif again and rosa["state"] == "BACKUP_CALLING":      # Elena did not pick up: HeatCare tries her once more
                hints.insert(0, ("rosa", data.HINTS["elena_retry"].format(time=clock(again))))
        if not who:
            told = self._outcome()
            if callback or (again and rosa["state"] == "BACKUP_CALLING"):
                pass
            elif told and walter["state"] in _OPEN and not self.extra["walter_run"] and _day(self.now) == "Thu":
                hints = [("walter", data.HINTS[("bridge_help" if told.get("path") == "reached_help" else "bridge") if rosa["state"] == "CONFIRMED" else "bridge_open"])]
            else:
                hints = [data.HINTS["wait" if self._next_due() else "end"]]
                news = next((i for i in reversed(self.feeds["dana"]) if i["kind"] in ("push", "plan", "prep")), None)
                if news and news["at"] == self.now.isoformat() and self._next_due():
                    hints = [data.HINTS[f"dana_{news['kind']}"]]
                elif setup["done"] and _day(self.now) == "Mon":
                    hints = [data.HINTS["setup_done" if setup["contact_opted_in"] else "setup_done_alone"]]
        hints = [h if isinstance(h, tuple) else (None, h) for h in hints]
        return {"focus": [person for person, _key in who], "hints": [text for _w, text in hints],
                "hint_who": [w for w, _text in hints]}

    def _changed(self):
        self.version += 1

    def _post(self, who: str, kind: str, text=None, at=None, **more) -> dict:
        at = at or self.now
        self.seq += 1
        item = {"id": self.seq, "at": at.isoformat(), "day": _day(at), "time": at.strftime("%H:%M"),
                "kind": kind, "text": text, **more}
        self.feeds[who].append(item)
        return item

    def _item(self, who: str, item_id: int) -> dict:
        return next(i for i in self.feeds[who] if i["id"] == item_id)

    def _today(self) -> list:
        day = _day(self.now)
        done = [{"time": e["time"], "label": e["label"], "done": True} for e in self.happened if e["day"] == day]
        due = [{"time": d["time"], "label": d["label"], "done": False} for d in self._next_due(limit=None) if d["day"] == day]
        return done + due

    def _dana_next(self, limit=3) -> list:
        """What comes next that concerns Mom, in Dana's words: no Walter, no engine-only timers."""
        rosa = self.episodes["rosa"]
        out = []
        for day, clock, what in _SCHEDULE:
            if (day, clock, what) in self.fired or _at(day, clock) <= self.now or what not in data.DANA_DUE:
                continue
            if what == "retry" and rosa["state"] not in ("SCHEDULED", "AWAITING_ELDER"):
                continue
            if what in ("checkin", "retry") and not self.setup["done"]:
                continue
            out.append((_at(day, clock), data.DANA_DUE[what]))
        for timer in self.timers:
            if timer["kind"] == "primary_timeout" and (rosa.get("ask_button_used") or rosa.get("local_contact_asked")):
                continue                                               # Dana has acted: that timer no longer concerns her
            if timer["who"] == "rosa" and timer["kind"] in data.DANA_DUE:
                alone = not rosa["has_local_contact"] and timer["kind"] in data.DANA_DUE_ALONE      # no neighbor agreed: nobody will be asked to knock
                out.append((datetime.datetime.fromisoformat(timer["at"]), (data.DANA_DUE_ALONE if alone else data.DANA_DUE)[timer["kind"]]))
        if "elena" in self.pending:
            out.append((datetime.datetime.fromisoformat(self.pending["elena"]["expires"]), data.DANA_DUE["ring_ends"]))
        out.sort(key=lambda x: x[0])
        return [{"day": _day(at), "time": at.strftime("%H:%M"), "label": label} for at, label in out[:limit]]

    def _scene(self):
        """Rosa's story ends with a person's choice (shown on the stage, not sent by HeatCare), then a bridge."""
        rosa = self.episodes["rosa"]
        if rosa["state"] == "CONFIRMED" and rosa.get("closed_by") == "local_contact":
            if rosa.get("reason") == "ac":                       # her AC is out: Elena takes her in
                return {"key": f"{self.runs}-cool", "kind": "cool", "text": data.COOLING_SCENE, "note": data.SCENE_NOTE, "card": dict(data.SCENE_CARD), "bridge": dict(data.BRIDGE)}
            return {"key": f"{self.runs}-stay", "kind": "stay", "text": data.STAY_SCENE, "note": data.SCENE_NOTE, "card": dict(data.SCENE_CARD), "bridge": dict(data.BRIDGE)}
        if rosa["state"] == "NEEDS_PERSON" and self.called_911:
            return {"key": f"{self.runs}-911", "kind": "911", "text": data.SCENE_911, "note": data.SCENE_911_NOTE, "card": dict(data.SCENE_911_CARD)}
        if rosa["state"] == "NEEDS_PERSON" and self.extra["police"].get("rosa"):      # Dana's own call (HeatCare never calls)
            return {"key": f"{self.runs}-police", "kind": "police", "text": data.SUMMARY["scene"], "note": data.SUMMARY["scene_note"],
                    "card": dict(data.SUMMARY["scene_card"])}
        return None

    def _rx_log(self, who):
        """The pharmacist's latest log entry for this person today, if any."""
        return next((i for i in reversed(self.feeds["pharmacy"]) if i["kind"] == "log" and i.get("person") == who), None)

    def _last_net(self):
        """Nobody has confirmed Rosa and the neighbor could not settle it: Dana herself and the pharmacy are left."""
        rosa = self.episodes["rosa"]
        if rosa["state"] != "NEEDS_PERSON" or self._rx_log("rosa") or self.called_911 or self.extra["rx_silent"]:
            return None
        lead = next((i["text"] for i in reversed(self.feeds["dana"]) if i["kind"] in ("status", "alert") and not i.get("own")), "")
        why = "help" if rosa.get("reason") == "backup_says_help" else "unavailable"      # Elena saw her, or Elena could not settle it
        return {"lead": lead, "why": why, "can_reach": rosa["has_primary"], "can_log": True}

    def _rosa_silent(self):
        """Rosa has the check-in text and has not answered: the clock can go to the second contact (her answer is 'none')."""
        retry = next((e for e in _SCHEDULE if e[2] == "retry"), None)
        if self.episodes["rosa"]["state"] != "AWAITING_ELDER" or not retry or retry in self.fired:
            return None
        return {"to": f"{retry[0]} {retry[1]}"}

    def _dana_choice(self):
        """Dana is alerted and has not acted: she can ask the neighbor, or nobody acts until the engine's timer."""
        rosa = self.episodes["rosa"]
        timer = next((t for t in self.timers if t["who"] == "rosa" and t["kind"] == "primary_timeout"), None)
        if rosa["state"] != "PRIMARY_ALERTED" or rosa["local_contact_asked"] or not timer:
            return None
        at = datetime.datetime.fromisoformat(timer["at"])
        # "alone": no neighbor agreed to be asked, so her own call is the only thing she can do. "called": she tried
        # her mom herself and got no answer (logged once; with a neighbor, the card comes back without that option)
        return {"to": f"{_day(at)} {at.strftime('%H:%M')}", "timeout": int(PRIMARY_TIMEOUT.total_seconds() // 60),
                "alone": not rosa["has_local_contact"], "called": self.extra["dana_called"]}

    def _outcome(self):
        """How Rosa's Thursday ended: who confirmed her, when, how long after Dana was alerted, and the other path."""
        rosa = self.episodes["rosa"]
        alert = next((i for i in self.feeds["dana"] if i["kind"] == "alert"), None)
        if rosa["state"] == "NEEDS_PERSON" and self.called_911:
            text = data.OUTCOME["help911"]
            return {"key": f"{self.runs}-{self.replays}-help911", "path": "help911", "time": self.called_911, "minutes": None,
                    "head": text["head"].format(time=self.called_911), "after": "", "how": text["how"], "other": text["other"],
                    "title": text["head"].format(time=self.called_911), "rows": self._recap("help911"), "bridge": self._bridge(False)}
        if rosa["state"] == "NEEDS_PERSON":
            # Her check-in is still open. The story ends here only when Dana has asked Mesa police to check on her
            # (her own call, from the summary HeatCare prepared); until then somebody still has a turn.
            called = self.extra["police"].get("rosa")
            if not called:
                return None
            text, log = data.OUTCOME["police"], self._rx_log("rosa")
            how = ("neighbor" if rosa["has_local_contact"] else "alone") + ("_no_reach" if log and log.get("outcome") == "no_reach" else "_none")
            rows, names = [], text["names"]
            if rosa["has_local_contact"]:
                door = self._went_door()
                rows.append({"who": "elena", "name": names["elena"], "time": door.strftime("%H:%M") if door else None,
                             "text": text["rows"]["elena_door" if door else "elena"]})
            rows.append({"who": "pharmacy", "name": names["pharmacy"], "time": log["time"] if log and log.get("outcome") == "no_reach" else None,
                         "text": text["rows"]["pharmacy_no_reach" if log and log.get("outcome") == "no_reach" else "pharmacy_none"]})
            rows.append({"who": "dana", "name": names["dana"], "text": text["rows"]["dana"], "time": called})
            rows.append({"who": "police", "name": data.ENDING["names"]["police"], "text": data.ENDING["police_found_rosa"], "time": None, "main": True})
            return {"key": f"{self.runs}-{self.replays}-police", "path": "police", "time": called, "minutes": None,
                    "head": text["head"].format(time=called), "after": "", "how": text["how"][how], "other": self._other(text),
                    "title": text["title"], "rows": rows, "bridge": self._bridge(False)}
        if rosa["state"] != "CONFIRMED":
            return None
        arranged = self.extra["arranged"]
        if arranged and arranged["kind"] == "follow_up":      # her pharmacist reached her; Dana arranged help: that closed it
            text, log = data.OUTCOME["follow_up"], self._rx_log("rosa")
            at = log["time"] if log else arranged["time"]
            return {"key": f"{self.runs}-{self.replays}-follow_up", "path": "follow_up", "time": at, "minutes": None,
                    "head": text["head"].format(time=at), "after": "",
                    "how": (text["how_help"].format(help=data.WALTER_HELP[arranged["what"]], time2=arranged["time"]) if arranged.get("what")
                            else text["how"].format(time2=arranged["time"])),       # the place she called is the help she arranged
                    "other": self._other(text), "title": text["head"].format(time=at), "rows": self._recap("follow_up", arranged=arranged),
                    "bridge": self._bridge(True)}
        by = rosa.get("closed_by")
        path = {"self": "self", "family": "reached", "pharmacist": "pharmacist"}.get(by) or ("asked" if rosa.get("ask_button_used") else "auto")
        if path in ("reached", "pharmacist") and rosa.get("local_contact_asked"):
            path += "_help" if path == "reached" and rosa.get("reason") == "backup_says_help" else "_last"
        elif path == "pharmacist" and not rosa["has_local_contact"]:
            path = "pharmacist_alone"
        done = next((i for i in reversed(self.feeds["dana"]) if i["kind"] == "status" and i.get("ok")), None)
        if not done and path.startswith("pharmacist") and self._rx_log("rosa"):
            done = self._rx_log("rosa")
        if not done:
            return None
        timeout = int(PRIMARY_TIMEOUT.total_seconds() // 60)
        minutes = None
        if alert:
            minutes = int((datetime.datetime.fromisoformat(done["at"]) - datetime.datetime.fromisoformat(alert["at"])).total_seconds() // 60)
        other = None if minutes is None else minutes - timeout if path == "auto" else minutes + timeout
        words = {"time": done["time"], "timeout": timeout, "minutes": minutes, "other": other}
        text = data.OUTCOME[path]
        told = text["how_called"] if path == "asked" and self.extra["dana_called"] else text["how"]
        how = (data.OUTCOME["silent_lead"] + " " if rosa.get("reason") == "no_reply" else "") + told.format(**words)
        if arranged and arranged["kind"] == "ac":             # her AC was the cause: Dana has arranged a ride or a loaner
            how += " " + data.OUTCOME["ac_arranged" + self._loaner()]
        other = data.OUTCOME["other_key"] if self._went_door() and path in ("reached_last", "pharmacist_last") else text["other"].format(**words)
        return {"key": f"{self.runs}-{self.replays}-{path}", "path": path, "time": done["time"], "minutes": minutes,
                "head": text["head"].format(**words),
                "after": data.OUTCOME["after"].format(**words) if minutes and path not in ("self", "pharmacist", "pharmacist_alone") else "",
                "how": how, "other": other, "title": text["head"].format(**words), "rows": self._recap(path, alert, done, arranged),
                "bridge": self._bridge(True, help=path == "reached_help")}

    # -- the ending screen: picture, what HeatCare did, and the path the viewer played -------------------------

    def _flow(self, who):
        """The path the viewer played on one street: a short tag per step, from the episode's own timeline plus
        what people did after the engine's last word (911, police, help arranged)."""
        ep, F = self.episodes[who], data.ENDING["flow"]
        name = data.PEOPLE_NAMES[who]
        obj = "her" if who == "rosa" else "him"
        voice = ep.get("channel") == "voice"
        tags, alerted = [], False
        for item in ep.get("timeline", []):
            at, n, pay = item["time"][11:16], item["name"], item.get("payload") or {}
            key, by = None, "heatcare"
            if item["type"] == "action":
                if n == "send_checkin":
                    key = "send_checkin_voice" if voice else "send_checkin_text"
                elif n == "call_elder":
                    key = "call_elder"
                elif n in ("auto_reply_211", "auto_reply_911", "call_local_contact_auto", "call_local_contact"):
                    key = n
                elif n == "urgent_alert_primary" and not alerted:
                    key, alerted = n, True
            else:
                if n == "elder_reply":
                    r = str(pay.get("reply", "")).strip()
                    key, by = (f"reply_{r}" if r in ("1", "2", "3") else "reply_other"), who
                elif n == "elder_call_unanswered":
                    key, by = n, who
                elif n in ("primary_timeout", "primary_tap_ask", "primary_tap_reached"):
                    key, by = n, "dana"
                elif n in ("local_key", "callback_key"):
                    k = str(pay.get("key", ""))
                    key, by = (f"{n}_{k}" if f"{n}_{k}" in F else None), "elena"
                elif n in ("local_no_pickup", "callback_no_pickup"):
                    key, by = n, "elena"
                elif n == "pharmacist_log":
                    key, by = f"rx_{pay.get('outcome')}", "pharmacy"
            if key and key in F:
                tags.append({"who": by, "time": at, "text": F[key].format(name=name, obj=obj, subj="she" if who == "rosa" else "he")})
        police = self.extra["police"].get(who)
        if who == "rosa":
            if self.called_911:
                tags.append({"who": "elena", "time": self.called_911, "text": F["called_911"]})
            arranged = self.extra["arranged"]
            if arranged and arranged["kind"] == "follow_up" and (self.extra.get("calls") or {}).get("pharmacy"):
                # what she did was call the pharmacy; the engine's "reached" event only closes the check-in behind it
                last = next((t for t in reversed(tags) if t["text"] == F["primary_tap_reached"]), None)
                if last:
                    last.update(text=F["dana_rx_call"], time=self.extra["calls"]["pharmacy"])
            if arranged and (arranged["kind"] == "ac" or arranged.get("what")):
                tags.append({"who": "dana", "time": arranged["time"], "text": F["dana_loaner" if self._loaner() else "dana_ride"]})
            if police:
                tags.append({"who": "dana", "time": police, "text": F["dana_police"]})
        else:
            if self.extra.get("walter_911"):
                tags.append({"who": "walter", "time": self.extra["walter_911"], "text": F["walter_911"]})
            arranged = self.extra["rx_arranged"].get("walter")
            if arranged:
                tags.append({"who": "pharmacy", "time": arranged.get("time"), "text": F["rx_" + arranged.get("what", "other")]})
            if police:
                tags.append({"who": "pharmacy", "time": police, "text": F["rx_police"]})
        if police:
            tags.append({"who": "police", "time": None, "text": F["found"].format(obj=obj)})
        n = 1
        while len(tags) > 8 and n < len(tags):                # too long: a step said twice in a row is said once
            if tags[n]["who"] == tags[n - 1]["who"] and tags[n]["text"] == tags[n - 1]["text"]:
                del tags[n - 1]
            else:
                n += 1
        if len(tags) > 8:                                     # the start and the end matter most
            tags = tags[:3] + tags[-5:]
        if tags:
            tags[-1]["last"] = True
        return tags

    def _ending(self, out):
        """Rosa's result card, made into the ending screen: which picture, what HeatCare did, the path played."""
        if not out:
            return out
        path, rosa, D = out["path"], self.episodes["rosa"], data.ENDING["did"]
        arranged = self.extra["arranged"]
        ac = bool(arranged and (arranged["kind"] == "ac" or arranged.get("what")))      # Dana called a place: that is the picture
        pid = {"self": "rosa_self", "auto": "rosa_elena_ok", "asked": "rosa_elena_ok", "reached_help": "rosa_elena_stays",
               "reached": "rosa_dana", "reached_last": "rosa_dana", "pharmacist": "rosa_pharmacist",
               "pharmacist_last": "rosa_pharmacist", "pharmacist_alone": "rosa_pharmacist", "follow_up": "rosa_pharmacist",
               "police": "rosa_police", "help911": "rosa_911"}.get(path, "rosa_self")
        if ac and path != "self":                          # the place Dana called: a 211 ride, or a City of Mesa AC loaner
            pid = "rosa_loaner" if self._loaner() else "rosa_cooling"
        neighbor = rosa["has_local_contact"]
        did = {
            "self": ["self", "quiet"],
            "asked": ["alert", "asked"], "auto": ["alert", "auto", "callback"],
            "reached": ["alert", "stop"], "reached_last": ["alert", "elena", "kept"],
            "reached_help": ["alert", "elena", "told"],
            "pharmacist": ["alert", "rx"], "pharmacist_last": ["alert", "elena", "rx"], "pharmacist_alone": ["alert", "rx"],
            "follow_up": ["alert"] + (["elena"] if neighbor else []) + ["rx", "places"],
            "police": ["alert"] + (["elena"] if neighbor else []) + ["rx", "police"],
            "help911": ["alert", "elena", "911", "flag"],
        }.get(path, ["alert"])
        if ac:
            did = did + ["loaner" if self._loaner() else "ride"]
        out = dict(out)
        if not out.get("rows") and path == "self":              # she answered herself: one row says so
            out["rows"] = [{"who": "rosa", "name": data.PEOPLE_NAMES["rosa"], "text": data.ENDING["rosa_self_row"],
                            "time": out.get("time"), "main": True}]
        out.update({"ending": pid, "pictures": list(data.ENDING["pictures"][pid]),
                    "captions": list(data.ENDING["captions"].get(pid, [])),
                    "did": [D[k] for k in did], "without": None if path == "self" else data.ENDING["without"],
                    # who made the call, when a person called 911 or the police (HeatCare never does)
                    "note": data.CLOSING["never_911"] if path == "help911" else data.CLOSING["never_police"] if path == "police" else None,
                    "flow": self._flow("rosa")})
        return out

    def _walter_outcome(self):
        """Walter's own ending screen, once a person has closed his Thursday (or police were asked)."""
        end = self._walter_end()
        if end not in ("self", "reached", "follow_up", "police", "911"):
            return None
        walter, log, E = self.episodes["walter"], self._rx_log("walter"), data.ENDING
        arranged = self.extra["rx_arranged"].get("walter")
        what = (arranged or {}).get("what")
        help_ = data.WALTER_HELP.get(what, "help")
        pid = {"self": "walter_self", "police": "walter_police", "911": "walter_911"}.get(end) or {"ride": "walter_cooling", "loaner": "walter_loaner"}.get(what, "walter_pharmacist")
        said = self._replied("walter")
        reason = walter.get("reason")
        R, names = E["walter_rows"], E["names"]
        row = lambda who, text, time=None: {"who": who, "name": names[who], "text": text, "time": time}
        rows = []
        if said:
            r = said[0]
            rows.append(row("walter", R["said_1"] if r == "1" else R["said_ac"] if reason == "ac" else R["said_help"] if reason == "help" else R["said_1"], said[1].strftime("%H:%M")))
        else:
            rows.append(row("walter", R["silent"]))
        if end == "911":
            rows.append(row("heatcare", R["offered"]))
            rows.append(row("walter", R["pressed_9"], self.extra["walter_911"]))
        elif end != "self":
            rows.append(row("heatcare", E["did"]["w_rx"].split(",")[0]))
        if log:
            rows.append(row("pharmacy", {"ok": R["rx_ok"], "follow_up": R["rx_follow"]}.get(log.get("outcome"), R["rx_no"]), log.get("time")))
        if arranged:
            rows.append(row("pharmacy", R["arranged"].format(help=help_), arranged.get("time")))
        police = self.extra["police"].get("walter")
        if police:
            rows.append(row("pharmacy", R["asked_police"], police))
            rows.append(row("police", R["police_found"]))
        rows[-1]["main"] = True
        did = [E["did"]["w_call"]]
        if end == "self":
            did.append(E["did"]["w_quiet"])
        elif end == "911":
            did += [E["did"]["w_911"], E["did"]["w_flag"]]
        else:
            if not said or reason not in ("ac", "help"):
                did.append(E["did"]["w_retry"])
            did.append(E["did"]["w_rx"])
            if arranged:
                did.append(E["did"]["w_help"])
            if police:
                did.append(E["did"]["w_police"])
        title = E["walter_title"][end].format(time=log["time"] if log else "")
        pictures, captions = list(E["pictures"][pid]), list(E["captions"].get(pid, []))
        if end == "police" and (self._outcome() or {}).get("path") == "police":   # both were found by police: one hospital room
            pictures[-1:], captions[-1:] = list(E["pictures"]["both_hospital"]), [E["captions"]["both_hospital"]]
        return {"key": f"{self.runs}-{self.replays}-{self.extra['walter_run']}-walter-{end}-{what}-{log['id'] if log else 0}", "end": end,
                "title": title, "rows": rows, "ending": pid, "pictures": pictures,
                "captions": captions, "did": did,
                "without": None if end == "self" else E["without_walter"],
                "note": data.CLOSING["never_police_walter"] if end == "police" else data.CLOSING["never_911_walter"] if end == "911" else None,
                "flow": self._flow("walter")}

    def _recap(self, path, alert=None, done=None, arranged=None):
        """The result card as rows, one per actor in the order things happened: who did what, and when if known."""
        rosa, text = self.episodes["rosa"], data.OUTCOME["recap"]
        timeout = int(PRIMARY_TIMEOUT.total_seconds() // 60)
        row = lambda who, key, time=None: {"who": who, "name": text["names"][who], "text": text[key].format(timeout=timeout), "time": time}
        at, end = (alert["time"] if alert else None), (done["time"] if done else None)
        door = self._went_door()
        elena_no = row("elena", "elena_door", door.strftime("%H:%M")) if door else row("elena", "elena_unsure")
        log = self._rx_log("rosa")
        rows = {
            "auto": lambda: [row("heatcare", "hc_alert", at), row("dana", "dana_meeting"), row("heatcare", "hc_auto"), row("elena", "elena_ok", end)],
            "asked": lambda: [row("heatcare", "hc_alert", at)] + ([row("dana", "dana_called")] if self.extra["dana_called"] else [])
                             + [row("dana", "dana_asked"), row("elena", "elena_ok", end)],
            "reached": lambda: [row("heatcare", "hc_alert", at), row("dana", "dana_reached", end)],
            "reached_last": lambda: [elena_no, row("dana", "dana_kept", end)],
            "reached_help": lambda: [row("elena", "elena_help"), row("heatcare", "hc_told"), row("dana", "dana_reached", end)],
            "pharmacist_last": lambda: [elena_no, row("dana", "dana_none"), row("pharmacy", "rx_reached", end)],
            "pharmacist_alone": lambda: [row("heatcare", "hc_alert", at), row("dana", "dana_none"), row("pharmacy", "rx_reached", end)],
            "pharmacist": lambda: [row("heatcare", "hc_alert", at), row("pharmacy", "rx_reached", end)],
            "follow_up": lambda: [row("pharmacy", "rx_follow", log["time"] if log else None), row("heatcare", "hc_places"),
                                  row("dana", "dana_ac" + self._loaner() if arranged and arranged.get("what") else "dana_arranged",
                                      arranged["time"] if arranged else None)],
            "help911": lambda: [row("elena", "elena_help"), row("heatcare", "hc_told"), row("elena", "elena_911", self.called_911)],
        }.get(path)
        if not rows:
            return None
        rows = rows()
        rows[-1]["main"] = True                               # the row that settled it (drawn heavier)
        if rosa.get("reason") == "no_reply" and path not in ("follow_up",):
            rows.insert(0, row("rosa", "rosa_silent"))
        if arranged and arranged["kind"] == "ac":
            rows.append(row("dana", "dana_ac" + self._loaner(), arranged.get("time")))
        if len(rows) > 5:                                     # the alert is the row a reader can do without
            rows = [r for r in rows if r["text"] != text["hc_alert"]]
        return rows

    def _other(self, text):
        """The other path named on the result card of endings 7 and 8."""
        if self._went_door():
            return data.OUTCOME["other_key"]
        return text["other" if self.episodes["rosa"]["has_local_contact"] else "other_alone"]

    # -- what the story remembers beside the engine's episode ------------------------------------------------

    def _has_key(self) -> bool:
        """Dana said Elena has a key, and Elena agreed to be asked. HeatCare never asks anyone to use it."""
        return bool(self.setup["has_key"] and self.setup["contact_opted_in"])

    def _replied(self, who="rosa"):
        """The elder's own first answer to today's check-in: (reply, time), or None."""
        for item in self.episodes[who].get("timeline", []):
            if item["type"] == "event" and item["name"] == "elder_reply":
                return str(item.get("payload", {}).get("reply", "")).strip(), datetime.datetime.fromisoformat(item["time"])
        return None

    def _cause(self):
        """Why Rosa's check-in was raised: her own answer (ac, help, unclear) or none (no_reply)."""
        said = self._replied("rosa")
        if not said:
            return "no_reply"
        return {"1": "ok", "2": "ac", "3": "help"}.get(said[0], "unclear")

    def _went_door(self):
        """Elena knocked and nobody answered (key 3 on her call back): when."""
        for item in self.episodes["rosa"].get("timeline", []):
            if item["type"] == "event" and item["name"] == "callback_key" and str(item.get("payload", {}).get("key")) == "3":
                return datetime.datetime.fromisoformat(item["time"])
        return None

    def _loaner(self) -> str:
        """"_loaner" when the help Dana arranged for Rosa's AC is the City of Mesa's AC loaner (else a 211 ride): "" """
        arranged = self.extra["arranged"]
        return "_loaner" if arranged and arranged.get("what") == "loaner" else ""

    def _referral(self):
        """Places Dana can call, on her phone: when the AC was the cause and Rosa is OK or has someone with her
        (endings 2, 3, 5, 6), or when her pharmacist logged "needs follow-up" (ending 7). It closes when she says
        help is arranged. Never after 911 or a request to the police."""
        rosa, arranged, log = self.episodes["rosa"], self.extra["arranged"], self._rx_log("rosa")
        if not rosa["has_primary"]:
            return None
        if arranged:
            kind = arranged["kind"]
        elif rosa["state"] == "NEEDS_PERSON" and log and log.get("outcome") == "follow_up" and not self.called_911 and not self.extra["police"].get("rosa"):
            kind = "follow_up"
        elif rosa["state"] == "CONFIRMED" and rosa.get("closed_by") != "self" and self._cause() == "ac":
            kind = "ac"
        else:
            return None
        text = data.REFERRAL[kind]
        at = log["time"] if log else ""
        calls = self.extra.get("calls") or {}
        rx_at, place = calls.get("pharmacy"), calls.get("place")
        pharmacy = None
        if kind == "follow_up":                               # her pharmacy first: what she hears is why the places matter
            pharmacy = {"name": data.PHARMACY, "calling": f"Calling {data.PHARMACY}… (simulated)",
                        "done": text["called"].format(time=rx_at) if rx_at else None,
                        "heard": copy.deepcopy(text["heard"]) if rx_at else None}
        # the tip follows the step she is at: the pharmacy, then one of the two places, then the button
        tip = (data.REFERRAL["tip_after"] if place else data.REFERRAL["ac"]["tip"] if kind == "ac" or rx_at else text["tip"])
        return {"key": f"{self.runs}-{self.replays}-referral-{kind}", "kind": kind, "title": text["title"],
                "lead": text["lead"].format(time=at, pharmacy_phone=data.PHARMACY_PHONE), "lead2": text.get("lead2"),
                "places": copy.deepcopy(data.PLACES), "pharmacy": pharmacy,
                "called": {"pharmacy": rx_at, "place": place},
                "button": data.REFERRAL["button"], "tip": tip, "line": data.HINTS[f"referral_{kind}"],
                # which place Dana calls is her choice of help, so the button waits for one call (and only one)
                "need_call": True, "tip_after": data.REFERRAL["tip_after"],
                "done": data.REFERRAL["done"].format(time=arranged["time"]) if arranged else None}

    @staticmethod
    def _spoken(moment: datetime.datetime) -> str:
        """A time as it is said aloud: 10:07 AM."""
        return moment.strftime("%I:%M %p").lstrip("0")

    def _summary(self):
        """The last rung, on Dana's phone: nobody has reached Rosa (her pharmacy logged Couldn't reach or No action,
        or nothing for 30 minutes), so HeatCare gives Dana the local police number and what to say. Whether to
        call is hers. Only the lines that are true on this path are listed."""
        rosa, log = self.episodes["rosa"], self._rx_log("rosa")
        if rosa["state"] != "NEEDS_PERSON" or not rosa["has_primary"] or self.called_911:
            return None
        if log:
            if log.get("outcome") not in ("no_reach", "no_action"):
                return None
        elif not self.extra["rx_silent"]:
            return None
        text, say, person = data.SUMMARY, data.SUMMARY["say"], data.PEOPLE["rosa"]
        high = next(d["high_f"] for d in data.FORECAST if d["day"] == "Thu")
        cause, said, door = self._cause(), self._replied("rosa"), self._went_door()
        lines = [say["who"].format(elder_full_name=person["full_name"], age=person["age"], address=person["address"]),
                 say[cause if cause in ("ac", "help", "no_reply") else "unclear"].format(high_f=high, reply_time=self._spoken(said[1]) if said else "")]
        seen = [say["door"].format(time=self._spoken(door))] if door else []
        if log and log.get("outcome") == "no_reach":
            seen.append(say["pharmacy"].format(time=self._spoken(datetime.datetime.fromisoformat(log["at"]))))
        if seen:
            lines.append(" ".join(seen))
        if self._tier_a_names():
            lines.append(say["medicines"])
        if self._has_key():
            lines.append(say["key"].format(contact_phone=data.PEOPLE["elena"]["phone"]))
        called = self.extra["police"].get("rosa")
        why = "no_reach" if log and log.get("outcome") == "no_reach" else "none"
        return {"key": f"{self.runs}-{self.replays}-summary", "why": why, "line": data.HINTS[f"summary_{why}"],
                "title": text["title"], "lead": text["lead"], "phone": text["phone"], "phone_note": text["phone_note"],
                "say_title": text["say_title"], "say": lines, "call": text["call"], "calling": data.POLICE["calling"],
                "police": data.POLICE["name"], "reached": data.ALERT_BUTTONS["reached"], "tip": text["tip"],
                "done": text["done"].format(time=called) if called else None, "done_next": text["done_next"]}

    def _walter_end(self):
        """How Walter's Thursday ended, once a person has closed it: self, reached, follow_up or police. None while
        somebody still has a turn (his pharmacist has not logged, or has not yet arranged help or asked police)."""
        walter, log = self.episodes["walter"], self._rx_log("walter")
        if walter.get("closed_by") == "self":
            return "self"
        if self.extra.get("walter_911"):                          # he pressed 9: he is talking to 911
            return "911"
        if not log:
            return None
        outcome, arranged = log.get("outcome"), self.extra["rx_arranged"].get("walter")
        if outcome == "ok":
            return "reached" if walter.get("reason") != "ac" or arranged else None      # his AC is out: help is arranged too
        if outcome == "follow_up":
            return "follow_up" if arranged else None
        if outcome == "no_reach":
            return "police" if self.extra["police"].get("walter") else None
        return "open"                                             # "No action": not offered on the stage for Walter

    def _rx_step(self):
        """What the pharmacist's tablet asks for after a log entry about someone with no family on file (Walter):
        what help was arranged, or the card for asking Mesa police to check on him."""
        walter, log = self.episodes["walter"], self._rx_log("walter")
        if walter["has_primary"] or not log or self._walter_end():
            return None
        outcome, text = log.get("outcome"), data.RX
        if outcome in ("ok", "follow_up"):
            return {"kind": "arrange", "person": "walter", "title": text["arrange"]["title"],
                    "options": dict(text["arrange"]["options"]), "button": text["arrange"]["button"]}
        if outcome != "no_reach" or log["id"] == self.extra["walter_retry"]:
            return None                                           # "Try Walter again": the log keys are back
        person, say, said = data.PEOPLE["walter"], text["police"]["say"], self._replied("walter")
        high = next(d["high_f"] for d in data.FORECAST if d["day"] == "Thu")
        reason = walter.get("reason")
        calls = 2 + sum(1 for i in self.feeds["pharmacy"] if i["kind"] == "log" and i.get("person") == "walter" and i.get("outcome") == "no_reach")
        second = (say[reason].format(time=self._spoken(said[1])) if reason in ("ac", "help") and said
                  else say["no_reply"].format(calls={3: "three", 4: "four"}.get(calls, str(calls))))
        return {"kind": "police", "person": "walter", "title": text["police"]["title"], "lead": text["police"]["lead"],
                "phone": text["police"]["phone"], "note": text["police"]["note"],
                "say": [say["who"].format(elder_full_name=person["full_name"], age=person["age"], address=person["address"], high_f=high), second],
                "asked": text["police"]["asked"], "retry": text["police"]["retry"], "can_retry": self.extra["walter_retry"] is None}

    def _rx_told(self):
        """What Rosa's pharmacist reads after logging: who takes over (her daughter). Nothing after "Reached — OK"."""
        rosa, log = self.episodes["rosa"], self._rx_log("rosa")
        if not log or not rosa["has_primary"] or log.get("outcome") == "ok":
            return None
        return data.RX["told_follow_up" if log.get("outcome") == "follow_up" else "told_summary"]

    def _roster_more(self) -> dict:
        """Lines for the pharmacy's list that are a person's doing, not the engine's: help arranged, police asked."""
        lines = []
        arranged, police = self.extra["rx_arranged"].get("walter"), self.extra["police"].get("walter")
        if arranged:
            lines.append(data.RX["arrange"]["line"].format(time=arranged["time"], what=data.RX["arrange"]["options"][arranged["what"]]))
        if police:
            lines.append(data.RX["police"]["line"].format(time=police))
        return {"walter": lines}

    def _beat(self):
        """What Dana has just been told, which the stage shows on her phone before the story moves on: her mom is
        confirmed OK (before the ending), or the neighbor could not settle it (before the card that asks who is left)."""
        rosa = self.episodes["rosa"]
        if not rosa["has_primary"]:
            return None
        told = lambda kind, item: {"key": f"{self.runs}-{self.replays}-{kind}-{item['id']}", "kind": kind, "ok": kind.startswith("ok_"),
                                   "item": item["id"], "line": data.BEATS[kind]["line"], "tip": data.BEATS[kind]["tip"]}
        arranged = self.extra["arranged"]
        if rosa["state"] == "CONFIRMED" and self._outcome() and not (arranged and arranged["kind"] == "follow_up"):
            done = next((i for i in reversed(self.feeds["dana"]) if i["kind"] == "status" and i.get("ok")), None)
            kind = {"self": "ok_self", "local_contact": "ok_seen", "family": "ok_reached", "pharmacist": "ok_pharmacy"}.get(rosa.get("closed_by"))
            if kind == "ok_reached" and rosa.get("reason") == "backup_says_help" and rosa.get("local_contact_asked"):
                kind = "ok_reached_help"                     # Elena is with her and said she needs help: "OK" is not the word
            return told(kind, done) if done and kind else None
        if self._last_net():
            last = next((i for i in reversed(self.feeds["dana"]) if i["kind"] in ("status", "alert") and not i.get("own")), None)
            reason = rosa.get("reason")
            kind = ({"backup_says_help": "help", "door_no_answer": "door", "backup_no_report": "no_report"}.get(reason)
                    or ("unavailable" if rosa.get("local_contact_asked") else "open"))
            return told(kind, last) if last else None
        return None

    def _bridge(self, safe, help=False):
        """The card between the two streets, while Walter's check-in is still open."""
        if self.episodes["walter"]["state"] not in _OPEN:
            return None
        return dict(data.BRIDGE_HELP if help else data.BRIDGE if safe else data.BRIDGE_OPEN)

    def _closing(self):
        """Both streets are done for the day. The first card has one line for each street (who did what), and says
        where the line is when a person called 911 or the police; the second card holds the slogan alone."""
        rosa, walter = self.episodes["rosa"], self.episodes["walter"]
        still = lambda ep: ep["state"] in _OPEN or ep["state"] == "SCHEDULED"
        out, referral, end = self._outcome(), self._referral(), self._walter_end()
        if (still(rosa) and not out) or (referral and not referral["done"]) or (still(walter) and not end) or self._rx_step():
            return None
        text, arranged, path = data.CLOSING, self.extra["arranged"], out["path"] if out else None
        ac = "_ac" + self._loaner() if arranged and arranged["kind"] == "ac" else ""
        if path == "self":
            rosa_line = text["rosa"]["self"]
        elif path in ("asked", "auto"):
            rosa_line = text["rosa"]["seen" + ac]
        elif path == "reached_help":
            rosa_line = text["rosa"]["help"]
        elif path == "help911":
            rosa_line = text["rosa"]["help911"]
        elif path in ("reached", "reached_last"):
            rosa_line = text["rosa"]["reached" + ac]
        elif path in ("pharmacist", "pharmacist_last", "pharmacist_alone"):
            rosa_line = text["rosa"]["pharmacist" + ac]
        elif path == "follow_up":                            # the place Dana called is named, as on Walter's street
            rosa_line = (text["rosa"]["follow_up_help"].replace("{help}", data.WALTER_HELP[arranged["what"]]) if arranged and arranged.get("what")
                         else text["rosa"]["follow_up"])
        elif path == "police":
            rosa_line = text["rosa"]["police_replied" if self._replied("rosa") else "police"]
        else:
            rosa_line = text["rosa_other"]
        said = walter.get("reason") if walter.get("reason") in ("ac", "help") else None      # what he answered himself, if he did
        if end == "self":
            walter_line = text["walter"]["self"]
        elif end == "reached":
            walter_line = text["walter"][f"reached_{said}" if said else "reached"]
        elif end == "follow_up":
            walter_line = text["walter"]["follow_up"]
        elif end == "police":
            walter_line = text["walter"][f"police_{said}" if said else "police"]
        elif end == "911":
            walter_line = text["walter"]["911"]
        else:
            walter_line = text["walter_other"]
        what = (self.extra["rx_arranged"].get("walter") or {}).get("what")
        walter_line = walter_line.replace("{help}", data.WALTER_HELP.get(what, "help"))
        cops = (path == "police", end == "police")       # who asked the police: Dana for Rosa, the pharmacist for Walter
        police = {(True, False): "never_police", (False, True): "never_police_walter", (True, True): "never_police_both"}.get(cops)
        notes = ([text["never_911"]] if path == "help911" else []) + ([text[police]] if police else [])
        log = self._rx_log("walter")
        return {"key": f"{self.runs}-{self.replays}-end-{log['id'] if log else 0}-{path}-{end}", "lines": [rosa_line, walter_line],
                "notes": notes, "slogan": data.SLOGAN,
                # both of them were found by police: the closing card shows them in one hospital room
                "pictures": list(data.ENDING["pictures"]["both_hospital"]) if cops == (True, True) else []}

    def _next_due(self, limit=4) -> list:
        due = [{"at": _at(day, clock).isoformat(), "day": day, "time": clock, "label": data.DUE_LABELS[what]}
               for day, clock, what in _SCHEDULE
               if (day, clock, what) not in self.fired and _at(day, clock) > self.now]
        waiting = [data.PEOPLE_NAMES[w] for w in ("rosa", "walter") if self.episodes[w]["state"] == "AWAITING_ELDER"]
        if waiting:                                  # once the check-in is out, the second contact says who it is for
            for d in due:
                if d["label"] == data.DUE_LABELS["retry"]:
                    d["label"] = data.RETRY_FOR.format(names=" and ".join(waiting))
        rosa = self.episodes["rosa"]
        acted = rosa.get("ask_button_used") or rosa.get("local_contact_asked")
        for timer in self.timers:
            at = datetime.datetime.fromisoformat(timer["at"])
            kind = "primary_timeout_acted" if timer["kind"] == "primary_timeout" and acted else timer["kind"]
            due.append({"at": timer["at"], "day": _day(at), "time": at.strftime("%H:%M"),
                        "label": data.DUE_LABELS[kind], "who": timer["who"],
                        "quiet": kind == "primary_timeout_acted"})       # nothing to see when it passes: Next event skips it
        for who in ("elena", "walter"):
            if who in self.pending:
                at = datetime.datetime.fromisoformat(self.pending[who]["expires"])
                due.append({"at": self.pending[who]["expires"], "day": _day(at), "time": at.strftime("%H:%M"),
                            "label": data.DUE_LABELS["ring_ends"].format(name=data.PEOPLE[who]["name"]), "who": who, "ring": True})
        due = sorted(due, key=lambda d: d["at"])
        return due if limit is None else due[:limit]

    # -- the engine ------------------------------------------------------------------------

    def _send(self, who: str, name: str, payload=None, at=None) -> list:
        """One event through the M0 engine. Returns the actions, each with its fixed text."""
        at = at or self.now
        self.seq += 1
        out = run_step(self.episodes[who], {"id": f"demo{self.runs}-{self.seq}", "name": name,
                                            "time": at.isoformat(), "payload": payload or {}})
        self.episodes[who] = out["episode"]
        self._apply(who, out["actions"], at)
        return out["actions"]

    def _apply(self, who: str, actions: list, at: datetime.datetime):
        """Deliver what the engine decided: each action lands in somebody's feed, or becomes a timer."""
        episode = self.episodes[who]
        for action in actions:
            name, text = action["name"], action.get("text")
            minutes = action.get("schedule_in_minutes")
            if name in ("send_checkin", "call_elder"):
                if who == "walter":
                    self._ring("walter", "first" if name == "send_checkin" else "second", text, at)
                elif name == "call_elder":
                    self._post("rosa", "call", text, at, state="no answer")
                else:
                    self._post("rosa", "in", text, at)
                    self._post("dana", "note", data.DANA_NOTES["checkin_sent"], at)
            elif name in ("auto_reply_211", "auto_reply_911"):
                self._post(who, "in" if episode["channel"] == "text" else "line", text, at, auto=name[-3:])     # "211" or "911"
            elif name == "urgent_alert_primary":
                for old in self.feeds["dana"]:
                    if old["kind"] == "alert":
                        old["superseded"] = True
                self._post("dana", "alert", text, at, closed=False)
            elif name == "start_primary_timer":
                self._timer("primary_timeout", who, at + PRIMARY_TIMEOUT)
            elif name in ("call_local_contact", "call_local_contact_ask", "call_local_contact_auto"):
                self.request_text = text
                if name == "call_local_contact_ask":
                    self._post("dana", "status", templates.render("caregiver_request_placed", episode), at, ok=False)
                self._ring("elena", "request", text, at)
            elif name == "retry_local_contact":
                self._timer("request_retry", who, at + datetime.timedelta(minutes=minutes), self.request_text or text)
            elif name in ("schedule_callback", "retry_callback"):
                self._timer("callback", who, at + datetime.timedelta(minutes=minutes), text)
                self.timers[-1]["retry"] = name == "retry_callback"        # the stage says so: she did not pick up the first one
            elif name in ("play_thankyou", "play_911_line"):
                self._post("elena", "line", text, at)
            elif name == "send_closing_text":
                self._post("elena", "in", text, at)
            elif name == "cancel_pending_local":
                self._drop_local(who)
            elif action.get("recipient") == "primary" and text:
                self._post("dana", "status", text, at, ok=name in _GOOD_NEWS)
        if episode["state"] not in _OPEN:
            self.timers = [t for t in self.timers if t["who"] != who]
            if who == "walter":
                self._end_ring("walter", "ended")
            if who == "rosa":
                self._drop_local(who)
                for item in self.feeds["dana"]:
                    if item["kind"] == "alert":
                        item["closed"] = True

    def _timer(self, kind: str, who: str, at: datetime.datetime, text=None):
        self.timers.append({"kind": kind, "who": who, "at": at.isoformat(), "text": text})

    def _ring(self, who: str, kind: str, text: str, at: datetime.datetime):
        self._end_ring(who, "ended")
        missed = self._missed(who, kind, at)                  # (looked up before this call joins the feed)
        item = self._post(who, "call", text, at, call=kind, state="ringing")
        self.pending[who] = {"call": kind, "feed_id": item["id"], "expires": (at + RING).isoformat()}
        if missed:
            self.pending[who]["again"] = missed

    def _missed(self, who: str, kind: str, at: datetime.datetime):
        """This call comes after one of the same kind that nobody picked up today: when that was, and how long ago,
        in the words the phone shows. None for a first call."""
        same = (kind, "first") if kind == "second" else (kind,)          # Walter's two calls are named first and second
        last = next((i for i in reversed(self.feeds[who]) if i["kind"] == "call" and i.get("call") in same), None)
        if not last or last.get("state") != "no answer" or last["day"] != _day(at):
            return None
        minutes = int((at - datetime.datetime.fromisoformat(last["at"])).total_seconds() // 60)
        if minutes <= 0:
            return None
        A = data.AGAIN
        gap = ((A["hour"] if minutes == 60 else A["hours"].format(n=minutes // 60)) if minutes % 60 == 0
               else A["minute"] if minutes == 1 else A["minutes"].format(n=minutes))
        return {"time": last["time"], "gap": gap, "missed": A["missed"].format(time=last["time"]), "line": A["line"].format(gap=gap)}

    def _end_ring(self, who: str, state: str):
        ring = self.pending.pop(who, None)
        if ring:
            self._item(who, ring["feed_id"])["state"] = state
        return ring

    def _drop_local(self, who: str):
        self.timers = [t for t in self.timers if not (t["who"] == who and t["kind"] in ("request_retry", "callback"))]
        self._end_ring("elena", "ended")

    def _heard(self, key: str, episode: dict, at=None):
        """A line the local contact hears that the engine does not list as an action (§8.5)."""
        if not episode["has_primary"]:
            key += "_no_primary"
        text = templates.render(key, episode)
        names = episode["names"]
        if not privacy_check(text, names.get("elder") or "", names.get("contact") or "",
                             episode.get("medicines_on_file", [])):
            raise HTTPException(status_code=500, detail="A message to the local contact failed the privacy check")
        self._post("elena", "line", text, at)

    # -- the clock ------------------------------------------------------------------------------

    def move_clock(self, minutes=None, to=None, next_day=False) -> dict:
        with self.lock:
            if next_day:
                target = datetime.datetime.combine(self.now.date() + datetime.timedelta(days=1), datetime.time(6, 0))
            elif to:
                try:
                    day, clock = to.split()
                    target = _at(day, clock)
                except (ValueError, IndexError):
                    raise HTTPException(status_code=400, detail='Give a time like "Thu 12:00"')
            elif isinstance(minutes, int) and 1 <= minutes <= 24 * 60:
                target = self.now + datetime.timedelta(minutes=minutes)
            else:
                raise HTTPException(status_code=400, detail="Give minutes (1 to 1440), a time, or next_day")
            if target <= self.now:
                raise _conflict("The demo clock only moves forward. Use Undo or Reset to go back.")
            self._save()
            target = min(target, _at(data.LAST_DAY, "23:59"))
            while True:
                due = self._earliest_due(target)
                if due is None:
                    break
                at, run, label = due
                self.now = max(self.now, at)
                self.happened.append({"day": _day(at), "time": at.strftime("%H:%M"), "label": label})
                run(at)
                if label == data.DUE_LABELS["checkin"]:           # the point "Try another path" goes back to
                    self.checkpoint = {k: copy.deepcopy(getattr(self, k)) for k in self._STORY}
                    self.checkpoint["photos"] = list(self.photos)
            self.now = target
            self._changed()
            return self.state()

    def _earliest_due(self, target: datetime.datetime):
        """The next thing that happens by `target`: (time, function), or None."""
        found = []
        for entry in _SCHEDULE:
            at = _at(entry[0], entry[1])
            if entry not in self.fired and at <= target:
                found.append((at, 0, lambda at, entry=entry: self._fire(entry, at), data.DUE_LABELS[entry[2]]))
        for timer in self.timers:
            at = datetime.datetime.fromisoformat(timer["at"])
            if at <= target:
                found.append((at, 1, lambda at, timer=timer: self._fire_timer(timer, at), data.DUE_LABELS[timer["kind"]]))
        for who in ("elena", "walter"):
            if who in self.pending:
                at = datetime.datetime.fromisoformat(self.pending[who]["expires"])
                if at <= target:
                    found.append((at, 2, lambda at, who=who: self._not_answered(who, at),
                                  data.DUE_LABELS["ring_ends"].format(name=data.PEOPLE[who]["name"])))
        if not found:
            return None
        at, _order, run, label = min(found, key=lambda f: (f[0], f[1]))
        return at, run, label

    def _fire(self, entry, at: datetime.datetime):
        self.fired.add(entry)
        what = entry[2]
        review = self.extra.get("rx_review")
        if review and review["state"] == "open" and what != "rx_review":
            self.extra["rx_review"] = {**review, "state": "unreviewed"}   # the clock moved on: the draft is never sent
        rosa = self.episodes["rosa"]
        if what == "level2_alert" and self.setup["done"]:
            names = self._tier_a_names()
            self._post("dana", "push", data.level2_alert(len(names)), at, title=data.PUSH_TITLE, names=names)
        elif what == "rx_review" and self.setup["done"] and self._tier_a_names():
            # HeatCare's draft waits for the pharmacist; nothing reaches Dana until it is approved
            self.extra["rx_review"] = {"state": "open", "at": at.strftime("%H:%M"),
                                       "names": [n for n in self._tier_a_names() if n in data.RX_REVIEW["notes"]]}
        elif what == "plan" and self.setup["done"]:
            self._make_plan(at)
        elif what == "checkin":
            if self.setup["done"] and self.setup["elder_opted_in"]:           # FR-S3: only after Rosa's YES
                rosa["has_local_contact"] = self.setup["contact_opted_in"]    # FR-S4: only after Elena's YES
                rosa["medicines_on_file"] = sorted(set(rosa["medicines_on_file"]) | set(self.setup["names"]))
                self._send("rosa", "checkin_due", at=at)
            self._send("walter", "checkin_due", at=at)
        elif what == "retry":
            for who in ("rosa", "walter"):
                if self.episodes[who]["state"] == "AWAITING_ELDER":
                    if who == "walter":
                        self._not_answered("walter", at)          # the first call is over before the second starts
                    self._send(who, "retry_due", at=at)
        elif what == "window_closes":
            for who in ("rosa", "walter"):
                if self.episodes[who]["state"] in _OPEN:
                    self._send(who, "window_closes", at=at)
        elif what == "day_ends":                                   # row 28: Thursday's episodes do not run into Friday
            for who in ("rosa", "walter"):
                if self.episodes[who]["state"] in _OPEN:
                    self._send(who, "day_ends", at=at)
        elif what == "heat_eases":
            for who in ("rosa", "walter"):
                if self.episodes[who]["state"] in _OPEN:
                    self._send(who, "heatrisk_below_3", at=at)
            if self.plan:
                self.plan_expired = True
            if self.setup["done"]:
                self._post("dana", "note", data.DANA_NOTES["heat_eases"], at)

    def _fire_timer(self, timer: dict, at: datetime.datetime):
        self.timers.remove(timer)
        who, kind = timer["who"], timer["kind"]
        if kind == "primary_timeout":
            self._send(who, "primary_timeout", at=at)       # the engine ignores it unless the caregiver is still alerted
        elif kind == "request_retry" and self.episodes[who]["state"] == "BACKUP_CALLING":
            self._ring("elena", "request", timer["text"], at)
        elif kind == "callback" and self.episodes[who]["state"] == "BACKUP_CHECKING":
            self._ring("elena", "callback", timer["text"], at)

    def _not_answered(self, who: str, at: datetime.datetime):
        ring = self._end_ring(who, "no answer")
        if not ring:
            return
        if who == "walter" and ring["call"] == "second":
            self._send("walter", "elder_call_unanswered", at=at)
        elif who == "elena":
            self._send("rosa", "local_no_pickup" if ring["call"] == "request" else "callback_no_pickup", at=at)

    # -- AI calls ------------------------------------------------------------------------------------

    def _tier_a_names(self) -> list:
        results = (self.setup["explain"] or {}).get("results", {})
        return [n for n in self.setup["names"] if results.get(n, {}).get("checked") is not False
                and results.get(n, {}).get("tier") == "A"]

    def _make_plan(self, at: datetime.datetime):
        results = self.setup["explain"]["results"]
        rosa = data.PEOPLE["rosa"]
        body = PlanBody(
            forecast=[{"day": d["day"], "heat_risk": d["heat_risk"], "high_f": d["high_f"]} for d in data.FORECAST],
            today=_day(at), medicines=[{"name": n, "id": results[n]["id"]} for n in self.setup["names"]],
            situation=data.SITUATION, person={"called": rosa["called"], "city": rosa["city"], "pronoun": rosa["pronoun"]})
        self.plan = {**run_plan(self.app, build_context(body)), "day": _day(at), "time": at.strftime("%H:%M")}
        self.source = self.plan["source"]
        self._post("dana", "plan", self.plan["push_text"], at)

    def add_medicines(self, items: list, save: bool = True) -> dict:
        """Bottle photos: (file name, bytes). The AI reads them; nothing is used until Dana confirms."""
        with self.lock:
            if not self.setup["permission"]:
                raise _conflict("Dana confirms she has her parent's permission first.")
            if self.setup["explain"]:
                raise _conflict("The medicines are already confirmed. Use Reset to start again.")
            if not items or len(self.setup["medicines"]) + len(items) > MAX_FILES:
                raise HTTPException(status_code=400, detail=f"Add 1 to {MAX_FILES} photos in total")
            if save:
                self._save()
            out = run_recognize(self.app, items)
            self.source = self.setup["recognize_source"] = out["source"]
            for (name, raw), result in zip(items, out["results"]):
                self.photos.append(raw)
                self.setup["medicines"].append({"file": name, **result,
                                                "photo": f"/api/demo/photo/{len(self.photos) - 1}?run={self.runs}"})
            self._changed()
            return self.state()

    def photo(self, index: int) -> bytes:
        with self.lock:
            if not 0 <= index < len(self.photos):
                raise HTTPException(status_code=404, detail="No such photo")
            return self.photos[index]

    def add_demo_bottles(self) -> dict:
        items = [(b["file"], (ROOT / "web" / "assets" / b["file"]).read_bytes()) for b in data.BOTTLES]
        return self.add_medicines(items, save=False)

    # -- what people do --------------------------------------------------------------------------------

    def act(self, actor: str, action: str, payload: dict) -> dict:
        with self.lock:
            handler = getattr(self, f"_{actor}_{action}", None)
            if handler is None or actor not in ("dana", "rosa", "elena", "walter", "pharmacist", "demo"):
                raise HTTPException(status_code=400, detail=f"Unknown action: {actor} {action}")
            self._save()
            try:
                handler(payload)
            except Exception:
                self.undo_quietly()
                raise
            self._changed()
            return self.state()

    def undo_quietly(self):
        """Put back the snapshot of a step that failed (no new version: nothing changed)."""
        snap = self.history.pop()
        for k, v in snap.items():
            setattr(self, k, v)

    # Dana, setup (§7.1)
    def _dana_permission(self, _payload):
        self.setup["permission"] = True

    def _dana_demo_bottles(self, _payload):
        self.add_demo_bottles()

    def _dana_remove_medicine(self, payload):
        """Dana takes one photo out before confirming (to retake it). Its bytes stay where they are, so the other
        photos keep their addresses; it is simply no longer one of her medicines."""
        medicines = self.setup["medicines"]
        if self.setup["explain"]:
            raise _conflict("The medicines are already confirmed.")
        index = payload.get("index")
        if not isinstance(index, int) or not 0 <= index < len(medicines):
            raise HTTPException(status_code=400, detail="No such medicine")
        del medicines[index]

    def _dana_confirm_medicines(self, payload):
        """Dana confirms or corrects every name, and chooses the ones HeatCare refused to name."""
        medicines = self.setup["medicines"]
        names = payload.get("names")
        if not medicines:
            raise _conflict("Add the bottle photos first.")
        if self.setup["explain"]:
            raise _conflict("The medicines are already confirmed.")
        if not isinstance(names, list) or len(names) != len(medicines) or not all(isinstance(n, str) and n.strip() for n in names):
            raise HTTPException(status_code=400, detail="Send one confirmed name for every medicine, in order")
        try:
            names = clean_names(names)
        except ValueError:
            raise HTTPException(status_code=400, detail="A medicine name may hold only letters, spaces and hyphens")
        out = run_explain(self.app, names)
        self.setup["names"], self.setup["explain"], self.source = names, out, out["source"]
        for medicine, name in zip(medicines, names):
            medicine["confirmed_name"] = name
            medicine["chosen_by_caregiver"] = not medicine.get("standard_name")

    def _dana_set_key(self, payload):
        """Does the neighbor have a key? Dana's own answer (default Yes), until the opt-in texts go out."""
        if self.setup["answered"]:
            raise _conflict("Setup is already finished.")
        if not isinstance(payload.get("value"), bool):
            raise HTTPException(status_code=400, detail="Send value: true or false")
        self.setup["has_key"] = payload["value"]

    def _dana_finish_setup(self, _payload):
        """The four questions and the local contact are the scenario's (§11.3). Rosa then gets her opt-in text."""
        if not self.setup["explain"]:
            raise _conflict("Confirm the medicines first.")
        if self.setup["answered"]:
            raise _conflict("Setup is already finished.")
        self.setup["answered"] = True
        self._post("rosa", "in", templates.render("elder_opt_in", self.episodes["rosa"]))
        self.pending["optin"] = "rosa"

    # Dana, the urgent alert (§7.3)
    def _dana_ask(self, _payload):
        if not self.state()["can"]["dana_ask"]:
            raise _conflict("Asking the local contact is not available now.")
        self._send("rosa", "primary_tap_ask")

    def _dana_reached(self, _payload):
        if self.episodes["rosa"]["state"] not in _OPEN:
            raise _conflict("There is no open check-in to close.")
        self._send("rosa", "primary_tap_reached")
        self._post("dana", "status", data.DANA_NOTES["reached"].format(time=self.now.strftime("%H:%M")), ok=True)

    def _dana_call_mom(self, payload):
        """Dana tries her mom herself (simulated: the person trying the demo says how the call goes). She picks up:
        that is "I reached her". No answer: logged once on her phone; the alert stays open and the timers run on."""
        if self.episodes["rosa"]["state"] not in _OPEN:
            raise _conflict("There is no open check-in.")
        if payload.get("answer"):
            return self._dana_reached({})
        if not self.extra["dana_called"]:
            self.extra["dana_called"] = self.now.strftime("%H:%M")
            self._post("dana", "status", data.DANA_NOTES["called"].format(time=self.extra["dana_called"]), ok=False, own=True)

    def _dana_arranged(self, payload):
        """Dana says help is arranged (the referral card's button). After "needs follow-up" she has called her mom
        first, so the check-in closes as reached by family; when the AC was the cause it was closed already."""
        referral = self._referral()
        if not referral or referral["done"]:
            raise _conflict("There is nothing to arrange now.")
        what = (self.extra.get("calls") or {}).get("place") or (payload.get("what") if payload.get("what") in ("ride", "loaner") else None)
        if referral["kind"] == "ac" and not what:             # (an older page sends no place: a 211 ride, as before)
            what = "ride"
        self.extra["arranged"] = {"kind": referral["kind"], "time": self.now.strftime("%H:%M"), "what": what}
        if referral["kind"] == "follow_up" and self.episodes["rosa"]["state"] in _OPEN:
            self._send("rosa", "primary_tap_reached")

    def _dana_ring(self, payload):
        """Dana calls a number on the card with places (simulated: nobody is called, and HeatCare sends nothing).
        After "needs follow-up" her pharmacy comes first; then one place, once: it is the help she arranges."""
        referral, what = self._referral(), payload.get("what")
        if not referral or referral["done"]:
            raise _conflict("There is nobody to call now.")
        calls = self.extra.setdefault("calls", {})
        if what == "pharmacy":
            if referral["kind"] != "follow_up" or calls.get("pharmacy"):
                raise _conflict("That call is already made.")
            calls["pharmacy"] = self.now.strftime("%H:%M")
        elif what in ("ride", "loaner"):
            if referral["kind"] == "follow_up" and not calls.get("pharmacy"):
                raise _conflict("Call the pharmacy first.")
            if calls.get("place"):
                raise _conflict("One place is already called.")
            calls["place"] = what
        else:
            raise HTTPException(status_code=400, detail="No such number")

    def _dana_call_police(self, _payload):
        """Dana asks Mesa police to check on her mom (her own call, simulated). HeatCare calls no one: nothing is
        sent, and the check-in stays open until somebody sees Rosa."""
        summary = self._summary()
        if not summary or summary["done"]:
            raise _conflict("There is no summary to call from now.")
        self.extra["police"]["rosa"] = self.now.strftime("%H:%M")

    # Elena, at Rosa's door, says she needs help and calls 911 herself. HeatCare never calls 911: this is her action,
    # shown on the stage; nothing is sent and the check-in stays open (Dana and the pharmacy already know).
    def _elena_call_911(self, _payload):
        rosa = self.episodes["rosa"]
        if rosa["state"] != "NEEDS_PERSON" or rosa.get("reason") != "backup_says_help" or self.called_911:
            raise _conflict("Elena is not with Rosa, or has already called.")
        self.called_911 = self.now.strftime("%H:%M")

    # Rosa
    def _rosa_reply(self, payload):
        text = str(payload.get("text", "")).strip()[:160]
        if not text:
            raise HTTPException(status_code=400, detail="An empty reply cannot be sent")
        self._post("rosa", "out", text)
        if self.pending.get("optin") == "rosa":
            if text.upper() == "YES":
                self.setup["elder_opted_in"] = True
                self._post("elena", "in", templates.render("local_opt_in", self.episodes["rosa"]))
                self.pending["optin"] = "elena"
            return
        rosa = self.episodes["rosa"]
        same_day = self.now.date().isoformat() == rosa["date"]       # a reply on another day is not about this check-in
        if same_day and rosa["state"] in _OPEN + ("CONFIRMED",):
            self._send("rosa", "elder_reply", {"reply": text})

    # Elena
    def _elena_reply(self, payload):
        text = str(payload.get("text", "")).strip()[:160]
        if self.pending.get("optin") != "elena" or not text:
            raise _conflict("Elena has no text to answer now.")
        self._post("elena", "out", text)
        if text.upper() == "YES":
            self.setup["contact_opted_in"] = True
        elif text.upper() == "STOP":
            self.setup["contact_declined"] = True
        else:
            return
        del self.pending["optin"]
        self.setup["done"] = True
        if not self.setup["contact_opted_in"]:
            self.setup["has_key"] = False                          # no neighbor to ask: the answer about her key is dropped
        self._post("dana", "note", data.DANA_NOTES[("setup_done_key" if self.setup["has_key"] else "setup_done") if self.setup["contact_opted_in"] else "setup_done_no_contact"])

    def _elena_key(self, payload):
        key = str(payload.get("key", ""))
        ring = self.pending.get("elena")
        if not ring or key not in ("1", "2", "3"):
            raise _conflict("Elena's phone is not ringing.")
        if ring["call"] == "callback" and key == "3" and self._has_key():
            raise _conflict("Elena has a key: she goes in, so she reports 1 or 2.")
        self._end_ring("elena", f"pressed {key}")
        episode = self.episodes["rosa"]
        if ring["call"] == "request":
            self._send("rosa", "local_key", {"key": key})
            if key != "1":
                self._heard("local_after_2", episode)
        else:
            if key == "1":
                self._heard("local_callback_1", episode)
            self._send("rosa", "callback_key", {"key": key})

    def _elena_no_pickup(self, _payload):
        if "elena" not in self.pending:
            raise _conflict("Elena's phone is not ringing.")
        self._not_answered("elena", self.now)

    # Walter
    def _walter_key(self, payload):
        key = str(payload.get("key", ""))
        if "walter" not in self.pending or key not in ("1", "2", "3", "yes"):
            raise _conflict("Walter's phone is not ringing.")
        self._end_ring("walter", "said yes" if key == "yes" else f"pressed {key}")
        self._send("walter", "elder_reply", {"reply": "1" if key == "yes" else key})     # §8.5: "or just say yes"
        # he needs help: on the same call he hears that he can be put through to 911 now (demo layer, not the engine;
        # the engine's own words to him, "If this is an emergency, call 911 now.", come first)
        if key == "3" and self.episodes["walter"].get("reason") == "help" and not self.extra.get("walter_911"):
            self.extra["walter_offer"] = True

    def _walter_connect_911(self, _payload):
        """Walter pressed 9 (or said yes) after HeatCare's offer: the call is put through to 911 (simulated). Walter
        chose it; HeatCare never calls 911 on its own. His pharmacy already has him pinned as urgent (info only)."""
        if not self.extra.get("walter_offer"):
            raise _conflict("Walter has no 911 offer open.")
        self.extra["walter_offer"] = False
        self.extra["walter_911"] = self.now.strftime("%H:%M")
        self._post("walter", "line", data.WALTER_911["connected"], tag="w911")

    def _walter_hang_up(self, _payload):
        """Walter hangs up instead: the pharmacy path goes on as before."""
        if not self.extra.get("walter_offer"):
            raise _conflict("Walter has no 911 offer open.")
        self.extra["walter_offer"] = False

    def _walter_no_answer(self, _payload):
        if "walter" not in self.pending:
            raise _conflict("Walter's phone is not ringing.")
        self._not_answered("walter", self.now)

    # The pharmacist (§7.5 item 31, state-table rows 25 and 26)
    def _pharmacist_approve_notes(self, _payload):
        """Before the heat: the pharmacist approves HeatCare's draft heat notes with one tap; then Dana sees them."""
        review = self.extra.get("rx_review")
        if not review or review["state"] != "open":
            raise _conflict("There are no heat notes waiting for review.")
        self.extra["rx_review"] = {**review, "state": "approved", "approved": self.now.strftime("%H:%M"), "day": _day(self.now)}
        self._post("dana", "prep", data.RX_REVIEW["dana_title"], names=review["names"])

    def _pharmacist_log(self, payload):
        who, outcome = payload.get("person"), payload.get("outcome")
        initials = "".join(c for c in str(payload.get("initials", "")) if c.isalpha())[:3].upper()
        if who not in self.episodes or outcome not in data.PHARMACIST_OUTCOMES:
            raise HTTPException(status_code=400, detail="Send a person (rosa or walter) and an outcome")
        if self.episodes[who]["state"] not in _OPEN:
            raise _conflict("That check-in is not open.")
        if not self.episodes[who]["has_primary"] and outcome not in data.PHARMACIST_OUTCOMES_ALONE:
            raise _conflict("With no family on file, log what happened on the call.")
        if self._rx_step():
            raise _conflict("Finish the step on the tablet first.")
        label = data.PHARMACIST_OUTCOMES[outcome]
        entry = self._post("pharmacy", "log", label, person=who, outcome=outcome, initials=initials)
        self._send(who, "pharmacist_log", {"outcome": outcome, "initials": initials})
        if self.episodes[who]["has_primary"]:                   # the entry is shown to the family if there is one
            self._post("dana", "status", data.DANA_NOTES["pharmacy_entry"].format(time=entry["time"], outcome=label),
                       ok=outcome == "ok")

    def _pharmacist_silent(self, payload):
        """Rosa's pharmacy logs nothing for 30 minutes (the stage moves the clock first): HeatCare goes back to Dana."""
        rosa = self.episodes["rosa"]
        if payload.get("person") != "rosa" or not self._last_net() or not rosa["has_primary"]:
            raise _conflict("Nobody is waiting on Rosa's pharmacy now.")
        self.extra["rx_silent"] = self.now.strftime("%H:%M")

    def _pharmacist_arrange(self, payload):
        """Walter has no family on file: his pharmacist says what help they arranged."""
        step, what = self._rx_step(), payload.get("what")
        if payload.get("person") != "walter" or not step or step["kind"] != "arrange":
            raise _conflict("There is nothing to arrange now.")
        if what not in data.RX["arrange"]["options"]:
            raise HTTPException(status_code=400, detail="Send what was arranged: ride, loaner or other")
        self.extra["rx_arranged"]["walter"] = {"what": what, "time": self.now.strftime("%H:%M")}
        self._post("pharmacy", "arranged", data.RX["arrange"]["options"][what], person="walter")

    def _pharmacist_police(self, payload):
        """The pharmacist asked Mesa police to check on Walter (their own call). HeatCare calls no one."""
        step = self._rx_step()
        if payload.get("person") != "walter" or not step or step["kind"] != "police":
            raise _conflict("There is no card to call from now.")
        self.extra["police"]["walter"] = self.now.strftime("%H:%M")
        self._post("pharmacy", "police", data.RX["police"]["asked"], person="walter")

    def _pharmacist_retry(self, payload):
        """Try Walter again, once: the tablet goes back to the three things a pharmacist can log."""
        step = self._rx_step()
        if payload.get("person") != "walter" or not step or step["kind"] != "police" or not step["can_retry"]:
            raise _conflict("Walter can be tried again once.")
        self.extra["walter_retry"] = self._rx_log("walter")["id"]

    def _demo_walter_street(self, _payload):
        """The stage goes to Walter's street. His is a parallel story, told in full every time: the clock goes back
        to Thursday 10:00 and his day starts again with HeatCare's first call. Rosa's story stays as it ended."""
        if self.episodes["rosa"]["state"] in ("SCHEDULED", "AWAITING_ELDER"):
            raise _conflict("Rosa's story comes first.")
        start = _at("Thu", "10:00")
        self.extra["walter_run"] += 1
        self.extra["rx_arranged"].pop("walter", None)
        self.extra["police"].pop("walter", None)
        self.extra["walter_retry"] = None
        self.episodes["walter"] = data.initial_episode("walter")
        self.feeds["walter"] = []
        self.feeds["pharmacy"] = [i for i in self.feeds["pharmacy"] if i.get("person") != "walter"]
        self.pending.pop("walter", None)
        self.timers = [t for t in self.timers if t["who"] != "walter"]
        self.fired.discard(("Thu", "12:00", "retry"))               # his second call is due again at 12:00
        self.now = start
        self._send("walter", "checkin_due", at=start)

    def _demo_replay(self, _payload):
        """Back to Thursday's check-in, with the setup kept: the same story, another path."""
        if self.checkpoint is None:
            raise _conflict("Thursday's check-in has not gone out yet.")
        for k, v in self.checkpoint.items():
            setattr(self, k, list(v) if k == "photos" else copy.deepcopy(v))
        self.replays += 1

    # A shortcut for presenters and tests: the whole default setup in one call.
    def _demo_quick_setup(self, payload):
        """Dana's four steps with the story's answers (the sample bottles). On the stage ("replies": false) Rosa and
        Elena answer their opt-in texts themselves; tests and shortcuts let them say YES at once."""
        if self.setup["permission"]:
            raise _conflict("Setup has already started. Use Reset first.")
        self._dana_permission({})
        self.add_demo_bottles()
        self._dana_confirm_medicines({"names": [m.get("standard_name") or b.get("picked_by_caregiver") or b["expected_name"]
                                                 for m, b in zip(self.setup["medicines"], data.BOTTLES)]})
        if isinstance(payload.get("key"), bool):                  # tests and presenters can say Elena has no key
            self.setup["has_key"] = payload["key"]
        self._dana_finish_setup({})
        self.setup["quick"] = True
        if payload.get("replies", True):
            self._rosa_reply({"text": "YES"})
            self._elena_reply({"text": "YES"})


# -- one session, or one per visitor ----------------------------------------------------------
# On a presenter's own computer every screen shares one session (the default). On a public link
# (HEATCARE_SESSIONS=visitor) each visitor gets their own, kept by a cookie, so people who try the
# demo at the same time do not move each other's story. Sessions live in memory only.

MAX_SESSIONS = 200            # the oldest unused session is dropped when a new visitor would exceed this
IDLE_SECONDS = 2 * 60 * 60    # a visitor's session is forgotten two hours after its last request
_sessions_lock = threading.Lock()


def per_visitor() -> bool:
    return os.environ.get("HEATCARE_SESSIONS", "shared").strip().lower() == "visitor"


def get_session(app, visitor: str | None = None) -> DemoSession:
    """The shared session, or (with a visitor id) that visitor's own."""
    if visitor is None:
        if getattr(app.state, "demo_session", None) is None:
            app.state.demo_session = DemoSession(app)
        return app.state.demo_session
    with _sessions_lock:
        sessions = getattr(app.state, "demo_sessions", None)
        if sessions is None:
            sessions = app.state.demo_sessions = {}
        now = time.monotonic()
        for key in [k for k, (_, seen) in sessions.items() if now - seen > IDLE_SECONDS]:
            del sessions[key]
        entry = sessions.pop(visitor, None)                     # re-inserted below: the dict stays in order of last use
        if entry is None and len(sessions) >= MAX_SESSIONS:
            del sessions[next(iter(sessions))]
        session = entry[0] if entry else DemoSession(app)
        sessions[visitor] = (session, now)
        return session
