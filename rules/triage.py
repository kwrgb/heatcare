"""
rules/triage.py — The order of the pharmacy's heat check-in list.

The pharmacist sees everyone still open today. HeatCare puts them in order with
fixed points, the same points for every patient, so a pharmacist can see exactly
why one person is above another. HeatCare ranks; the pharmacist decides whom to call.

No AI call is made here. One input comes from the AI layer: the number of tier A
medicines on file, which the caregiver confirmed after the model read the labels
(AI-1) and matched them to the CDC guidance (AI-2), with the combination rule
applied by the program (rules/combination.py).

Points (a product decision, not a clinical standard):
    What she or her neighbor reported      help asked / neighbor says help / reply unclear            +4
                                           AC not working                                             +3
    Silence                                no reply / no answer at the door / neighbor never reported +2
      (silence can mean she is out; a report of trouble is a stronger signal than silence)
    No one else is handling it (NEEDS_PERSON: family and neighbor could not settle it)         +2
    No family or neighbor on file          +1
    Today is HeatRisk Level 4              +1
Her own words count even when a later step changes the engine's reason: if she said her AC
is out and then did not answer the door, the row keeps "AC not working" (+3), not silence.
Among people with the same points, more tier A heat-risk medicines comes first (counted up
to 2), then whoever has waited longer since she was flagged.

Why medicines break ties instead of adding points (Dec 9, after IBM Bob's review of the
backtest): as added points, medicines lifted silent people, who are often just out, above
people who had reported trouble, and fewer at-risk people were reached in the first calls.
As the tie-breaker they never jump a reported problem, and they still decide who is first
among equally urgent people.
"""

from typing import Iterable

REASON_POINTS = {
    "help": 4, "backup_says_help": 4, "unclear": 4,      # someone said something is wrong
    "ac": 3,                                             # she said her AC is out
    "no_reply": 2, "backup_no_report": 2, "door_no_answer": 2, "": 2,   # silence: she may be out
}
REASON_LABEL = {
    "help": "Asked for help", "backup_says_help": "Neighbor says help is needed",
    "door_no_answer": "No answer at the door", "ac": "AC not working", "unclear": "Reply unclear",
    "no_reply": "No reply", "backup_no_report": "Neighbor didn't report back", "": "No reply",
}
NEEDS_PERSON_POINTS = 2
MED_TIEBREAK_MAX = 2
NO_CONTACTS_POINTS = 1
LEVEL4_POINTS = 1


def score(row: dict) -> tuple[int, list[tuple[str, int]]]:
    """
    Points for one open row, and the parts that make them up. Medicines are not points;
    rank() uses them to break ties.

    row keys: reason (engine reason, "" if none yet), said (her own reply today: ac, help or unclear; optional),
    state (engine state),
    has_primary (bool), has_local_contact (bool), heat_risk (int).
    """
    reason = row.get("reason") or ""
    said = row.get("said") or ""                 # what she herself replied today (ac, help, unclear), if anything:
    if REASON_POINTS.get(said, 0) > REASON_POINTS.get(reason, 2):   # a later "no answer at the door" must not erase it
        reason = said
    parts = [(REASON_LABEL.get(reason, "No reply"), REASON_POINTS.get(reason, 2))]
    if row.get("state") == "NEEDS_PERSON":
        parts.append(("No one else is handling it", NEEDS_PERSON_POINTS))
    if not row.get("has_primary") and not row.get("has_local_contact"):
        parts.append(("No family or neighbor on file", NO_CONTACTS_POINTS))
    if int(row.get("heat_risk") or 0) >= 4:
        parts.append(("Level 4 heat today", LEVEL4_POINTS))
    return sum(p for _, p in parts), parts


def medicines(row: dict) -> int:
    """Tier A medicines that count for the tie-break (at most 2)."""
    return min(int(row.get("tier_a_count") or 0), MED_TIEBREAK_MAX)


def rank(rows: Iterable[dict], use_medicines: bool = True) -> list[dict]:
    """Rows in list order: most points first; then more tier A medicines; then longest waiting.
    use_medicines=False drops the medicine tie-break (used only to measure what it adds)."""
    scored = []
    for r in rows:
        points, parts = score(r)
        scored.append({**r, "points": points, "parts": parts})
    scored.sort(key=lambda r: (-r["points"], -(medicines(r) if use_medicines else 0), r.get("flagged_at") or 0))
    for i, r in enumerate(scored, 1):
        r["rank"] = i
    return scored


def explain(row: dict) -> str:
    """One line for the pharmacist: 'Asked for help +4 · No one else is handling it +2 · ...'"""
    return " · ".join(f"{label} +{p}" for label, p in row["parts"])
