"""
eval/escalation_sim.py — Escalation benchmark: how fast does a real person learn
that an older adult living alone did not answer?

    python eval/escalation_sim.py                    # default: 2,000 runs per case, seed 7
    python eval/escalation_sim.py --runs 500 --seed 1
    python eval/escalation_sim.py --out eval/results/escalation_sim.json

What it does
------------
It drives the EXISTING escalation engine (escalation.engine.step) with synthetic
heat days. The engine is not changed and not copied: every state change and every
action below comes from step(). This script only plays the world around it: the
clock, the older adult, the family member, the neighbor and the pharmacist.

Ground truth is planted per synthetic person (for example "on the floor and cannot
reach the phone", or "fine, just out of the house"), so every result can be checked
against what was really going on.

What is engine output and what is an assumption
-----------------------------------------------
* WHEN HeatCare alerts a person, and WHOM, is engine output (state table rows,
  constants: check-in 10:00, retry call 12:00, 30-minute family timer, 10-minute
  retry, 20-minute callback, call window 08:00-20:00).
* How fast people react (family sees the alert, neighbor picks up, pharmacist
  opens the view) is an ASSUMPTION. The values are in ASSUMPTIONS below and in the
  results file, and the "first alert sent" numbers do not depend on them at all.

Baselines (stated honestly)
---------------------------
* alert_only: a heat alert reaches the older adult, nothing follows. No person is
  ever told that she did not answer. Zero by construction, not by measurement.
* one_family_alert: one alert to family at 12:00 if she has not answered (at once
  if she said she needs help), no timer, no neighbor, no pharmacy view. Same
  family behavior as in the HeatCare run. People without family get nothing.

In every arm we count only what the system itself arranges. A family member's own
calls outside the system (to a neighbor, to 911) are left out of every arm alike.

Outputs: a results JSON (default eval/results/<date>_escalation_sim.json).
"""

import argparse
import copy
import datetime
import heapq
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from escalation.engine import step                          # noqa: E402  (the engine under test)
from escalation import constants as C                       # noqa: E402

DATE = "2026-07-09"
CHECKIN = 10 * 60                                           # minutes after midnight
RETRY = 12 * 60
WINDOW_CLOSE = 20 * 60
DAY_END = 23 * 60 + 59

# ---------------------------------------------------------------------------
# Synthetic people
# ---------------------------------------------------------------------------

# Reply pattern -> ground truth. "at_risk" means she really needs a person today.
PATTERNS = {
    "replies_ok":       {"truth": "fine",              "at_risk": False},
    "misses_text_answers_call": {"truth": "fine",      "at_risk": False},
    "ac_broken":        {"truth": "ac_broken",         "at_risk": True},
    "asks_help":        {"truth": "needs_help",        "at_risk": True},
    "unclear_reply":    {"truth": "unwell",            "at_risk": True},
    "never_replies_out":  {"truth": "fine_but_away",   "at_risk": False},
    "never_replies_down": {"truth": "cannot_reach_phone", "at_risk": True},
}

# Who is on file for her.
SETUPS = {
    "family_and_neighbor": {"has_primary": True,  "has_local_contact": True,  "channel": "text"},
    "family_only":         {"has_primary": True,  "has_local_contact": False, "channel": "text"},
    "neighbor_only":       {"has_primary": False, "has_local_contact": True,  "channel": "text"},
    "landline_pharmacy_only": {"has_primary": False, "has_local_contact": False, "channel": "voice"},
}

# Mixed population for one headline number. ASSUMED shares, not data.
POPULATION_MIX = {
    "patterns": {"replies_ok": 0.70, "misses_text_answers_call": 0.07, "ac_broken": 0.06,
                 "asks_help": 0.02, "unclear_reply": 0.03, "never_replies_out": 0.08,
                 "never_replies_down": 0.04},
    "setups": {"family_and_neighbor": 0.45, "family_only": 0.30, "neighbor_only": 0.10,
               "landline_pharmacy_only": 0.15},
}

ASSUMPTIONS = {
    "reply_delay_text_min": "exponential, mean 15 min after the 10:00 text, capped at 110",
    "landline_checkin": "a landline check-in is a call: 'replies_ok' people answer it (85%) or are treated as 'misses_text_answers_call'",
    "family_sees_alert": "70%: exponential mean 5 min; 20%: uniform 15-60 min; 10%: uniform 120-360 min (busy, phone away)",
    "family_after_seeing": "calls her (2 min). If she answers: taps 'I reached her'. If not, and a neighbor is on file and the ask button is still there: taps 'Ask the neighbor' (80%)",
    "neighbor_pickup": "each request call or callback is picked up 75% of the time, 1 min after ringing",
    "neighbor_can_go": "85% press 1 (can go now), else 2",
    "neighbor_at_door": "callback key follows the ground truth: fine -> 1; cannot reach phone -> 3 (no answer at the door) or 2 if she sees her through a window or has a key (50%); needs help / unwell -> 2; AC broken -> 2 (50%) else 1",
    "pharmacist": "opens the pharmacy view at 11:00, 14:00 and 17:00, each 70% of the time; calls every flagged, unconfirmed row; logs 'Reached - OK' if she answers, else 'Couldn't reach'",
    "away_person_returns": "'never_replies_out': 50% come home between 14:00 and 18:00 and reply 1",
    "unanswered_call_rings": "an unanswered call ends after 2 min",
}

FLAGGED_STATES = {"PRIMARY_ALERTED", "BACKUP_CALLING", "BACKUP_CHECKING", "NEEDS_PERSON"}
OPEN_STATES = set(C.OPEN_STATE_VALUES)
HUMAN_RECIPIENTS = {"primary", "local_contact"}


def _iso(minute: float) -> str:
    minute = min(max(minute, 0), 24 * 60 - 1 / 60)
    secs = int(round(minute * 60))
    return f"{DATE}T{secs // 3600:02d}:{(secs % 3600) // 60:02d}:{secs % 60:02d}"


def _episode(setup: dict, pid: str) -> dict:
    return {
        "person_id": pid, "date": DATE, "has_primary": setup["has_primary"],
        "has_local_contact": setup["has_local_contact"], "channel": setup["channel"],
        "state": "SCHEDULED", "reason": "", "closed_by": None,
        "backup_call_attempts": 0, "elder_contacts_today": 0,
        "primary_timer_started_at": None, "backup_timer_started_at": None,
        "pending_backup_call": False, "ask_button_used": False, "local_contact_asked": False,
        "names": {"elder": "Rosa", "primary": "Dana" if setup["has_primary"] else None,
                  "contact": "Elena" if setup["has_local_contact"] else None,
                  "pronoun": "she", "possessive": "her"},
        "medicines_on_file": [], "has_fluid_limit": False, "inside_call_window": True,
        "event_ids_seen": [], "timeline": [],
    }


# ---------------------------------------------------------------------------
# Human behavior (assumptions; see ASSUMPTIONS)
# ---------------------------------------------------------------------------

def _family_delay(rng):
    u = rng.random()
    if u < 0.70:
        return rng.expovariate(1 / 5)
    if u < 0.90:
        return rng.uniform(15, 60)
    return rng.uniform(120, 360)


class Person:
    """The older adult's side: can she answer a text or a call at a given minute?"""

    def __init__(self, pattern, setup, rng):
        self.pattern = pattern
        self.rng = rng
        self.channel = setup["channel"]
        if pattern == "replies_ok" and self.channel == "voice" and rng.random() > 0.85:
            self.pattern = pattern = "misses_text_answers_call"
        self.returns_at = None
        if pattern == "never_replies_out" and rng.random() < 0.5:
            self.returns_at = rng.uniform(14 * 60, 18 * 60)

    def first_reply(self):
        """(minute, reply) of her own answer to the 10:00 check-in, or None."""
        p = self.pattern
        code = {"replies_ok": "1", "ac_broken": "2", "asks_help": "3",
                "unclear_reply": "so hot cant get up"}.get(p)
        if code is None:
            return None
        delay = 1.0 if self.channel == "voice" else min(self.rng.expovariate(1 / 15), 110)
        return CHECKIN + delay, code

    def answers_phone(self, minute):
        p = self.pattern
        if p == "never_replies_down":
            return False
        if p == "never_replies_out":
            return self.returns_at is not None and minute >= self.returns_at
        if p == "misses_text_answers_call":
            return minute >= RETRY - 1
        return True


# ---------------------------------------------------------------------------
# One simulated day with HeatCare (engine-driven)
# ---------------------------------------------------------------------------

def simulate_heatcare(pattern, setup_name, rng, pid="p"):
    setup = SETUPS[setup_name]
    person = Person(pattern, setup, rng)
    ep = _episode(setup, pid)
    queue, seq = [], [0]
    log = {"first_alert_sent": None, "first_aware": None, "first_aware_who": None,
           "first_contact": None, "first_contact_who": None, "closed_by": None,
           "neighbor_calls": 0, "neighbor_door_visits": 0, "humans_told_to_call_911": 0,
           "heatcare_calls_to_emergency_services": 0, "unmatched_events": 0,
           "actions": []}

    def push(minute, name, payload=None, kind="engine"):
        seq[0] += 1
        heapq.heappush(queue, (minute, seq[0], kind, name, payload or {}))

    def aware(minute, who):
        if log["first_aware"] is None:
            log["first_aware"], log["first_aware_who"] = minute, who

    def contact(minute, who):
        if log["first_contact"] is None:
            log["first_contact"], log["first_contact_who"] = minute, who

    def neighbor_call(minute, kind):
        log["neighbor_calls"] += 1
        if rng.random() < 0.75:
            aware(minute + 1, "neighbor")
            if kind == "request":
                key = "1" if rng.random() < 0.85 else "2"
                push(minute + 1, "local_key", {"key": key})
            else:
                push(minute + 1, "callback_key", {"key": door_key()})
        else:
            push(minute + 2, "local_no_pickup" if kind == "request" else "callback_no_pickup")

    def door_key():
        t = PATTERNS[person.pattern]["truth"]
        if t in ("fine", "fine_but_away"):
            # An away person is not home; the neighbor finds no answer at the door.
            return "1" if t == "fine" or person.answers_phone(now[0]) else "3"
        if t == "cannot_reach_phone":
            return "2" if rng.random() < 0.5 else "3"
        if t in ("needs_help", "unwell"):
            return "2"
        return "2" if rng.random() < 0.5 else "1"

    now = [0.0]
    push(CHECKIN, "checkin_due")
    push(RETRY, "retry_due")
    push(WINDOW_CLOSE, "window_closes")
    push(DAY_END, "day_ends")
    fr = person.first_reply()
    if fr:
        push(fr[0], "elder_reply", {"reply": fr[1]})
    if person.returns_at is not None:
        push(person.returns_at, "elder_reply", {"reply": "1"})
    for t in (11 * 60, 14 * 60, 17 * 60):
        if rng.random() < 0.70:
            push(t, "pharmacist_opens_view", kind="world")

    n = 0
    while queue:
        minute, _, kind, name, payload = heapq.heappop(queue)
        now[0] = minute
        if ep["state"] in ("CONFIRMED", "EXPIRED") and kind == "world" and name != "pharmacist_opens_view":
            continue
        if kind == "world":
            if name == "family_sees":
                aware(minute, "family")
                if ep["state"] in ("CONFIRMED", "EXPIRED"):
                    continue
                if person.answers_phone(minute + 2):
                    contact(minute + 2, "family")
                    push(minute + 2, "primary_tap_reached")
                elif (ep["state"] == "PRIMARY_ALERTED" and ep["has_local_contact"]
                      and not ep["local_contact_asked"] and rng.random() < 0.8):
                    push(minute + 3, "primary_tap_ask")
            elif name == "neighbor_rings":
                neighbor_call(minute, payload["kind"])
            elif name == "pharmacist_opens_view":
                if ep["state"] in FLAGGED_STATES or (
                        ep["state"] == "AWAITING_ELDER" and minute >= RETRY):
                    aware(minute, "pharmacist")
                    if person.answers_phone(minute + 3):
                        contact(minute + 3, "pharmacist")
                        push(minute + 5, "pharmacist_log", {"outcome": "ok"})
                    else:
                        push(minute + 5, "pharmacist_log", {"outcome": "couldnt_reach"})
            elif name == "elder_call_rings":
                if person.answers_phone(minute):
                    push(minute + 1, "elder_reply", {"reply": "1" if person.pattern in (
                        "replies_ok", "misses_text_answers_call", "never_replies_out") else
                        {"ac_broken": "2", "asks_help": "3"}.get(person.pattern, "x")})
                else:
                    push(minute + 2, "elder_call_unanswered")
            continue

        # Engine event
        if name == "callback_key":
            log["neighbor_door_visits"] += 1
            contact(minute, "neighbor")
        n += 1
        ev = {"id": f"{pid}-{n}", "name": name, "time": _iso(minute), "payload": payload}
        before = ep["state"]
        ep, actions = step(ep, ev)
        if not actions and ep["timeline"] and ep["timeline"][-1].get("note") == "no matching row":
            log["unmatched_events"] += 1
        for a in actions:
            log["actions"].append((round(minute, 1), a["name"], a["recipient"]))
            rec, an = a["recipient"], a["name"]
            if rec not in ("elder", "primary", "local_contact"):
                log["heatcare_calls_to_emergency_services"] += 1
            if "911" in an and rec == "local_contact" or an == "auto_reply_911":
                log["humans_told_to_call_911"] += 1
            if an == "urgent_alert_primary":
                if log["first_alert_sent"] is None:
                    log["first_alert_sent"] = minute
                push(minute + _family_delay(rng), "family_sees", kind="world")
            elif an == "start_primary_timer":
                push(minute + C.PRIMARY_TIMEOUT.total_seconds() / 60, "primary_timeout")
            elif an in ("call_local_contact", "call_local_contact_ask", "call_local_contact_auto"):
                if log["first_alert_sent"] is None:
                    log["first_alert_sent"] = minute
                push(minute, "neighbor_rings", {"kind": "request"}, kind="world")
            elif an == "retry_local_contact":
                push(minute + a["schedule_in_minutes"], "neighbor_rings", {"kind": "request"}, kind="world")
            elif an in ("schedule_callback", "retry_callback"):
                push(minute + a["schedule_in_minutes"], "neighbor_rings", {"kind": "callback"}, kind="world")
            elif an == "call_elder":
                push(minute, "elder_call_rings", kind="world")
        if before != ep["state"] and ep["state"] == "NEEDS_PERSON" and not ep["has_primary"] \
                and log["first_alert_sent"] is None:
            # Pinned in the pharmacy view: the only rung left. It is a status page, so
            # "sent" here means "flagged for the pharmacist", not a message.
            log["first_alert_sent_pharmacy_flag"] = minute

    log["closed_by"] = ep["closed_by"]
    log["final_state"] = ep["state"]
    return log


# ---------------------------------------------------------------------------
# Baseline: one family alert, no further escalation (counterfactual, no engine)
# ---------------------------------------------------------------------------

def simulate_one_family_alert(pattern, setup_name, rng):
    setup = SETUPS[setup_name]
    person = Person(pattern, setup, rng)
    out = {"first_alert_sent": None, "first_aware": None, "first_aware_who": None,
           "first_contact": None, "first_contact_who": None, "neighbor_door_visits": 0,
           "heatcare_calls_to_emergency_services": 0}
    if not setup["has_primary"]:
        return out
    fr = person.first_reply()
    if fr and fr[1] != "1":
        t = fr[0]
    elif fr and fr[1] == "1":
        return out
    else:
        t = RETRY
        if person.answers_phone(RETRY):          # answers the 12:00 call: no alert
            return out
    out["first_alert_sent"] = t
    seen = t + _family_delay(rng)
    out["first_aware"], out["first_aware_who"] = seen, "family"
    if person.answers_phone(seen + 2):
        out["first_contact"], out["first_contact_who"] = seen + 2, "family"
    return out


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

HOURS = (1, 2, 3, 4, 6, 10)


def _rel(m):
    return None if m is None else m - CHECKIN


def summarize(logs, key):
    vals = [_rel(l.get(key)) for l in logs]
    got = sorted(v for v in vals if v is not None)
    n = len(vals)
    s = {"n": n, "share_never_by_day_end": round(1 - len(got) / n, 4) if n else None,
         "median_min_after_checkin": round(statistics.median(got), 1) if got else None,
         "p90_min_after_checkin": round(got[int(0.9 * (len(got) - 1))], 1) if got else None}
    for h in HOURS:
        s[f"share_within_{h}h"] = round(sum(1 for v in got if v <= h * 60) / n, 4) if n else None
    return s


def who_first(logs, key):
    out = {}
    for l in logs:
        w = l.get(key) or "nobody"
        out[w] = out.get(w, 0) + 1
    return {k: round(v / len(logs), 4) for k, v in sorted(out.items())}


def run_case(pattern, setup_name, runs, seed):
    rng = random.Random(f"{seed}-{pattern}-{setup_name}")
    hc = [simulate_heatcare(pattern, setup_name, rng, pid=f"{setup_name}-{pattern}-{i}") for i in range(runs)]
    rng_b = random.Random(f"{seed}-{pattern}-{setup_name}-b")
    b1 = [simulate_one_family_alert(pattern, setup_name, rng_b) for _ in range(runs)]
    sent = [l.get("first_alert_sent") or l.get("first_alert_sent_pharmacy_flag") for l in hc]
    res = {
        "pattern": pattern, "setup": setup_name, "truth": PATTERNS[pattern]["truth"],
        "at_risk": PATTERNS[pattern]["at_risk"], "runs": runs,
        "heatcare": {
            "first_alert_sent_to_a_person": summarize([{"x": s} for s in sent], "x"),
            "a_person_knows": summarize(hc, "first_aware"),
            "who_knows_first": who_first(hc, "first_aware_who"),
            "a_person_spoke_with_her_or_was_at_her_door": summarize(hc, "first_contact"),
            "closed_by": who_first(hc, "closed_by"),
            "neighbor_calls_per_person": round(statistics.mean(l["neighbor_calls"] for l in hc), 3),
            "neighbor_door_visits_per_person": round(statistics.mean(l["neighbor_door_visits"] for l in hc), 3),
            "heatcare_calls_to_emergency_services": sum(l["heatcare_calls_to_emergency_services"] for l in hc),
            "times_a_person_was_told_when_to_call_911": sum(l["humans_told_to_call_911"] for l in hc),
        },
        "baseline_alert_only": {
            "a_person_knows": {"n": runs, "share_never_by_day_end": 1.0,
                               "note": "By construction: an alert-only system tells no person that she did not answer."},
        },
        "baseline_one_family_alert": {
            "a_person_knows": summarize(b1, "first_aware"),
            "a_person_spoke_with_her_or_was_at_her_door": summarize(b1, "first_contact"),
        },
    }
    return res, hc


def run_population(runs, seed):
    rng = random.Random(f"{seed}-population")
    pats, pw = zip(*POPULATION_MIX["patterns"].items())
    sets, sw = zip(*POPULATION_MIX["setups"].items())
    hc, b1, meta = [], [], []
    for i in range(runs):
        p, s = rng.choices(pats, pw)[0], rng.choices(sets, sw)[0]
        hc.append(simulate_heatcare(p, s, rng, pid=f"pop-{i}"))
        b1.append(simulate_one_family_alert(p, s, rng))
        meta.append((p, s))
    risk = [i for i, (p, _) in enumerate(meta) if PATTERNS[p]["at_risk"]]
    fine = [i for i, (p, _) in enumerate(meta) if not PATTERNS[p]["at_risk"]]
    return {
        "people": runs,
        "at_risk_people": len(risk),
        "heatcare_at_risk_a_person_knows": summarize([hc[i] for i in risk], "first_aware"),
        "baseline_one_family_alert_at_risk_a_person_knows": summarize([b1[i] for i in risk], "first_aware"),
        "heatcare_at_risk_spoke_or_door": summarize([hc[i] for i in risk], "first_contact"),
        "baseline_one_family_alert_at_risk_spoke_or_door": summarize([b1[i] for i in risk], "first_contact"),
        "neighbor_door_visits_per_100_people": round(100 * statistics.mean(l["neighbor_door_visits"] for l in hc), 2),
        "neighbor_door_visits_to_people_who_were_fine_per_100_people":
            round(100 * sum(hc[i]["neighbor_door_visits"] for i in fine) / runs, 2),
        "heatcare_calls_to_emergency_services": sum(l["heatcare_calls_to_emergency_services"] for l in hc),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--runs", type=int, default=2000, help="runs per (pattern, setup) case")
    ap.add_argument("--population", type=int, default=20000, help="people in the mixed population")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    cases, total_911 = [], 0
    for setup in SETUPS:
        for pattern in PATTERNS:
            res, _ = run_case(pattern, setup, a.runs, a.seed)
            cases.append(res)
            total_911 += res["heatcare"]["heatcare_calls_to_emergency_services"]
    pop = run_population(a.population, a.seed)
    total_911 += pop["heatcare_calls_to_emergency_services"]

    out = {
        "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "engine": "escalation.engine.step (unchanged)",
        "seed": a.seed, "runs_per_case": a.runs,
        "clock": "minutes after the 10:00 check-in",
        "engine_constants": {"checkin": "10:00", "retry_call": "12:00",
                             "primary_timeout_min": C.PRIMARY_TIMEOUT.total_seconds() / 60,
                             "backup_retry_min": C.BACKUP_RETRY.total_seconds() / 60,
                             "backup_callback_min": C.BACKUP_CALLBACK.total_seconds() / 60,
                             "call_window": "08:00-20:00"},
        "assumptions": ASSUMPTIONS, "population_mix": POPULATION_MIX,
        "heatcare_calls_to_emergency_services_total": total_911,
        "population": pop, "cases": cases,
    }
    assert total_911 == 0, "HeatCare must never contact emergency services"
    path = Path(a.out) if a.out else ROOT / "eval" / "results" / f"{datetime.date.today()}_escalation_sim.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    for c in cases:
        if c["pattern"] == "never_replies_down":
            k = c["heatcare"]["a_person_knows"]
            b = c["baseline_one_family_alert"]["a_person_knows"]
            d = c["heatcare"]["a_person_spoke_with_her_or_was_at_her_door"]
            print(f"{c['setup']:24s} knows: median {k['median_min_after_checkin']} min, "
                  f"<=3h {k['share_within_3h']:.0%} | door/reached <=4h {d['share_within_4h']:.0%} "
                  f"| one-family-alert <=3h {b['share_within_3h']:.0%}")
    print("HeatCare calls to emergency services:", total_911)
    return out


if __name__ == "__main__":
    main()
