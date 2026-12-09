"""
eval/triage_backtest.py — Pharmacy list order: does HeatCare's ranking put the
pharmacist's first calls on the people who most need them?

    python eval/triage_backtest.py                       # 200 days x 500 patients, seed 7
    python eval/triage_backtest.py --days 50 --people 300 --seed 1

What it does
------------
Each synthetic day has a pharmacy with P enrolled patients. Every patient's day is
driven by the EXISTING escalation engine (escalation.engine.step), with the same
people model as eval/escalation_sim.py (reply patterns, contact setups, family and
neighbor behavior, all imported from it). The engine is not changed.

At the 14:00 look at the list, the open rows are the people the engine has not
closed: flagged (family alerted, neighbor calling or checking, needs a person) or
still silent after the 12:00 call. The pharmacist has time for K calls. We compare
four orders of the same list:

* heatcare            rules/triage.py: points (reason + state + no contacts + Level 4), ties broken by tier A medicines
* heatcare_no_meds    the same without the medicine tie-break: what the AI-read medicines add
* meds_as_points      the Dec 8 first version: medicines added as points (+1 each, max +2); kept to show why it changed
* flag_order          first flagged, first called (a plain queue)
* alphabetical        by name; names are random, so this is a random order

Ground truth (planted, so the result can be checked)
---------------------------------------------------
* at_risk: from the reply pattern, exactly as in escalation_sim.py.
* serious: an at-risk person whose day would turn serious without a person soon.
  ASSUMPTION: the chance rises with tier A medicines on file and on a Level 4 day,
  following CDC's statement that these medicine types make heat more dangerous.
  Values are in ASSUMPTIONS and in the results file. The medicine count of each
  patient is drawn independently of what happens to her that day.

Because "serious" depends on the medicines by assumption, the gain from the medicine
term only says: IF CDC's premise holds, ranking by it gets the pharmacist to those
people sooner. It is not clinical validation. The other terms come straight from the
engine's state and need no such assumption.

Output: eval/results/<date>_triage_backtest.json
"""

import argparse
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

from escalation.engine import step                                  # noqa: E402  (unchanged engine)
from escalation import constants as C                               # noqa: E402
from eval.escalation_sim import (CHECKIN, RETRY, WINDOW_CLOSE, PATTERNS, SETUPS, POPULATION_MIX,  # noqa: E402
                                 FLAGGED_STATES, Person, _episode, _family_delay, _iso)
from rules.triage import medicines, rank                            # noqa: E402

VIEW_AT = 14 * 60
CALLS = (5, 10, 20)
ORDERS = ("heatcare", "heatcare_no_meds", "meds_as_points", "flag_order", "alphabetical")

ASSUMPTIONS = {
    "review": "Dec 9: IBM Bob reviewed and reproduced the Dec 8 version (no leakage, fair comparison; medicines as points reached fewer at-risk people). Medicines became a tie-breaker; planted facts got their own random stream. Also Dec 9: her own reply (AC out, help, unclear) is kept when a later step changes the engine's reason.",
    "people_model": "imported from eval/escalation_sim.py (reply patterns, contact setups, POPULATION_MIX, family and neighbor behavior)",
    "pharmacist": "looks at the list once, at 14:00, and has time for K calls (K = 5, 10, 20); no pharmacist acts before 14:00",
    "tier_a_medicines_on_file": "0: 40%, 1: 35%, 2: 18%, 3: 7% (independent of the day's events)",
    "heat_level_today": "Level 3 or Level 4, 50/50 per day, same for every patient that day",
    "serious_base": "cannot_reach_phone 0.45, needs_help 0.45, unwell 0.35, ac_broken 0.20; people who are fine: 0",
    "serious_medicines": "+0.12 per tier A medicine (CDC: these medicine types add danger in heat)",
    "serious_level4": "+0.08 on a Level 4 day",
}
MED_SHARES = [(0, 0.40), (1, 0.35), (2, 0.18), (3, 0.07)]
SERIOUS_BASE = {"cannot_reach_phone": 0.45, "needs_help": 0.45, "unwell": 0.35, "ac_broken": 0.20}


def simulate_until(pattern, setup_name, rng, stop, pid):
    """One patient's day through the engine, up to `stop` minutes, with no pharmacist.
    Same world as escalation_sim.simulate_heatcare, minus the pharmacy view."""
    setup = SETUPS[setup_name]
    person = Person(pattern, setup, rng)
    ep = _episode(setup, pid)
    queue, seq, now = [], [0], [0.0]
    flagged_at = [None]
    said = [""]                                            # her own reply today, if it was not "1"

    def push(minute, name, payload=None, kind="engine"):
        seq[0] += 1
        heapq.heappush(queue, (minute, seq[0], kind, name, payload or {}))

    def door_key():
        t = PATTERNS[person.pattern]["truth"]
        if t in ("fine", "fine_but_away"):
            return "1" if t == "fine" or person.answers_phone(now[0]) else "3"
        if t == "cannot_reach_phone":
            return "2" if rng.random() < 0.5 else "3"
        if t in ("needs_help", "unwell"):
            return "2"
        return "2" if rng.random() < 0.5 else "1"

    def neighbor_call(minute, kind):
        if rng.random() < 0.75:
            if kind == "request":
                push(minute + 1, "local_key", {"key": "1" if rng.random() < 0.85 else "2"})
            else:
                push(minute + 1, "callback_key", {"key": door_key()})
        else:
            push(minute + 2, "local_no_pickup" if kind == "request" else "callback_no_pickup")

    push(CHECKIN, "checkin_due")
    push(RETRY, "retry_due")
    push(WINDOW_CLOSE, "window_closes")
    fr = person.first_reply()
    if fr:
        push(fr[0], "elder_reply", {"reply": fr[1]})
    if person.returns_at is not None:
        push(person.returns_at, "elder_reply", {"reply": "1"})

    n = 0
    while queue and queue[0][0] <= stop:
        minute, _, kind, name, payload = heapq.heappop(queue)
        now[0] = minute
        if ep["state"] in ("CONFIRMED", "EXPIRED") and kind == "world":
            continue
        if kind == "world":
            if name == "family_sees":
                if person.answers_phone(minute + 2):
                    push(minute + 2, "primary_tap_reached")
                elif (ep["state"] == "PRIMARY_ALERTED" and ep["has_local_contact"]
                      and not ep["local_contact_asked"] and rng.random() < 0.8):
                    push(minute + 3, "primary_tap_ask")
            elif name == "neighbor_rings":
                neighbor_call(minute, payload["kind"])
            elif name == "elder_call_rings":
                if person.answers_phone(minute):
                    push(minute + 1, "elder_reply", {"reply": "1" if person.pattern in (
                        "replies_ok", "misses_text_answers_call", "never_replies_out") else
                        {"ac_broken": "2", "asks_help": "3"}.get(person.pattern, "x")})
                else:
                    push(minute + 2, "elder_call_unanswered")
            continue
        n += 1
        if name == "elder_reply" and payload.get("reply") != "1" and not said[0]:
            said[0] = {"2": "ac", "3": "help"}.get(payload.get("reply"), "unclear")
        ep, actions = step(ep, {"id": f"{pid}-{n}", "name": name, "time": _iso(minute), "payload": payload})
        if flagged_at[0] is None and (ep["state"] in FLAGGED_STATES or (ep["state"] == "AWAITING_ELDER" and minute >= RETRY)):
            flagged_at[0] = minute
        for a in actions:
            an = a["name"]
            if an == "urgent_alert_primary":
                push(minute + _family_delay(rng), "family_sees", kind="world")
            elif an == "start_primary_timer":
                push(minute + C.PRIMARY_TIMEOUT.total_seconds() / 60, "primary_timeout")
            elif an in ("call_local_contact", "call_local_contact_ask", "call_local_contact_auto"):
                push(minute, "neighbor_rings", {"kind": "request"}, kind="world")
            elif an == "retry_local_contact":
                push(minute + a["schedule_in_minutes"], "neighbor_rings", {"kind": "request"}, kind="world")
            elif an in ("schedule_callback", "retry_callback"):
                push(minute + a["schedule_in_minutes"], "neighbor_rings", {"kind": "callback"}, kind="world")
            elif an == "call_elder":
                push(minute, "elder_call_rings", kind="world")
    if ep["state"] == "AWAITING_ELDER" and stop >= RETRY and flagged_at[0] is None:
        flagged_at[0] = RETRY
    return ep, flagged_at[0], person, said[0]


def _draw(rng, shares):
    u, acc = rng.random(), 0.0
    for value, p in shares:
        acc += p
        if u < acc:
            return value
    return shares[-1][0]


def one_day(day, people, seed):
    rng = random.Random(f"{seed}-triage-{day}")            # the engine's world (replies, family, neighbor)
    facts = random.Random(f"{seed}-facts-{day}")           # planted facts: medicines, "serious", names
    level = 4 if facts.random() < 0.5 else 3
    pats, pw = zip(*POPULATION_MIX["patterns"].items())
    sets, sw = zip(*POPULATION_MIX["setups"].items())
    rows = []
    for i in range(people):
        p, s = rng.choices(pats, pw)[0], rng.choices(sets, sw)[0]
        meds = _draw(facts, MED_SHARES)
        ep, flagged_at, person, said = simulate_until(p, s, rng, VIEW_AT, f"d{day}-{i}")
        truth = PATTERNS[person.pattern]["truth"]
        at_risk = PATTERNS[person.pattern]["at_risk"]
        p_serious = 0.0
        if at_risk:
            p_serious = min(1.0, SERIOUS_BASE[truth] + 0.12 * meds + (0.08 if level == 4 else 0))
        serious = at_risk and facts.random() < p_serious
        name = f"{facts.random():.8f}"
        # On the list: open and flagged. By 14:00 every open row is flagged (a silent person is
        # flagged at the 12:00 call at the latest), so the flagged_at test drops no one in practice.
        if ep["state"] in C.OPEN_STATE_VALUES and flagged_at is not None:
            rows.append({"id": i, "name": name, "state": ep["state"], "reason": ep["reason"] or "", "said": said,
                         "tier_a_count": meds, "has_primary": ep["has_primary"],
                         "has_local_contact": ep["has_local_contact"], "heat_risk": level,
                         "flagged_at": flagged_at, "at_risk": at_risk, "serious": serious, "truth": truth})
    orders = {
        "heatcare": rank(rows),
        "heatcare_no_meds": rank(rows, use_medicines=False),
        "meds_as_points": sorted(rank(rows, use_medicines=False),
                                 key=lambda r: (-(r["points"] + medicines(r)), r["flagged_at"])),
        "flag_order": sorted(rows, key=lambda r: (r["flagged_at"], r["id"])),
        "alphabetical": sorted(rows, key=lambda r: r["name"]),
    }
    out = {"level": level, "list_length": len(rows), "at_risk_on_list": sum(r["at_risk"] for r in rows),
           "serious_on_list": sum(r["serious"] for r in rows)}
    for name, ordered in orders.items():
        m = {}
        for k in CALLS:
            top = ordered[:k]
            m[f"at_risk_in_first_{k}"] = sum(r["at_risk"] for r in top)
            m[f"serious_in_first_{k}"] = sum(r["serious"] for r in top)
            m[f"fine_in_first_{k}"] = sum(not r["at_risk"] for r in top)
        ranks = [i for i, r in enumerate(ordered, 1) if r["serious"]]
        m["serious_mean_position"] = statistics.mean(ranks) if ranks else None
        out[name] = m
    return out


def summarize(days):
    def total(order, key):
        return sum(d[order][key] for d in days)
    serious = sum(d["serious_on_list"] for d in days)
    at_risk = sum(d["at_risk_on_list"] for d in days)
    res = {"days": len(days),
           "mean_list_length": round(statistics.mean(d["list_length"] for d in days), 1),
           "mean_at_risk_on_list": round(at_risk / len(days), 1),
           "mean_serious_on_list": round(serious / len(days), 1),
           "orders": {}}
    for o in ORDERS:
        r = {}
        for k in CALLS:
            r[f"first_{k}_calls"] = {
                "serious_reached_share": round(total(o, f"serious_in_first_{k}") / serious, 3) if serious else None,
                "at_risk_reached_share": round(total(o, f"at_risk_in_first_{k}") / at_risk, 3) if at_risk else None,
                "calls_to_people_who_were_fine_share": round(total(o, f"fine_in_first_{k}") / (k * len(days)), 3),
            }
        pos = [d[o]["serious_mean_position"] for d in days if d[o]["serious_mean_position"] is not None]
        r["serious_mean_position_on_list"] = round(statistics.mean(pos), 1) if pos else None
        res["orders"][o] = r
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="HeatCare pharmacy list ranking backtest.")
    ap.add_argument("--days", type=int, default=200)
    ap.add_argument("--people", type=int, default=500)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    days = []
    for d in range(a.days):
        days.append(one_day(d, a.people, a.seed))
        if (d + 1) % 20 == 0:
            print(f"  {d + 1}/{a.days} days", flush=True)
    summary = summarize(days)
    report = {"what": "Pharmacy list order backtest (eval/triage_backtest.py)",
              "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "days": a.days, "people_per_day": a.people, "seed": a.seed, "view_at": "14:00",
              "assumptions": ASSUMPTIONS, "summary": summary,
              "limits": ["Simulation: reply patterns, behavior and the 'serious' chance are assumptions, not field data.",
                         "The medicine term helps only because 'serious' is assumed to rise with tier A medicines (CDC's premise).",
                         "One look at the list at 14:00; real pharmacists look more often and call back (11:00 and 17:00 not modeled).",
                         "Medicine counts are drawn independently of what happens that day; in real populations they may correlate.",
                         "No AI call is made in ranking; the medicine count comes from labels the caregiver confirmed."]}
    out = Path(a.out) if a.out else ROOT / "eval" / "results" / f"{datetime.date.today()}_triage_backtest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("Written:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
