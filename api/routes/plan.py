"""
api/routes/plan.py — POST /api/plan (§9.2) and its program checks.

The program builds the facts the model may use (heat levels, counts, the three
situation answers), the model writes one push sentence and three actions, and
the program checks every string. If a check fails, the sample plan is returned
and labeled "sample".
"""

import logging
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.providers import ProviderError, SampleProvider
from api.routes.explain import ask_with_one_retry
from api.routes.recognize import _name
from api.texts import (ACTION_MAX_WORDS, COMBO_ID, HEAT_LABELS, PUSH_MAX_WORDS, library,
                       model_ids, word_count)
from rules.combination import apply_combination_rule
from rules.safety import is_safe

router = APIRouter()
log = logging.getLogger("heatcare.plan")

MAX_MEDICINES = 20
_DAY = re.compile(r"^[A-Za-z]{3,9}$")
# A short name or place: letters, spaces, dots, apostrophes and hyphens only,
# so nothing typed by a person can carry instructions into the prompt.
_SHORT = re.compile(r"^[A-Za-z][A-Za-z .'\-]{0,29}$")
_NUMBER = re.compile(r"\d+")


class ForecastDay(BaseModel):
    day: str
    heat_risk: int = Field(ge=0, le=4)
    high_f: int | None = Field(default=None, ge=-60, le=140)


class MedicineIn(BaseModel):
    name: str
    id: str


class Situation(BaseModel):
    # §7: the four situation questions (G-23, corrected in review).
    has_working_ac: bool
    lives_alone: bool
    has_fluid_limit: bool
    confirmer: Literal["caregiver", "self"] = "caregiver"   # stored; not sent to the model


class Person(BaseModel):
    called: str                                    # what the caregiver calls the person: "Mom"
    city: str
    pronoun: Literal["she", "he", "they"] = "they"


class PlanBody(BaseModel):
    forecast: list[ForecastDay] = Field(min_length=1, max_length=7)
    today: str
    medicines: list[MedicineIn] = Field(max_length=MAX_MEDICINES)
    situation: Situation
    person: Person


def build_context(body: PlanBody) -> dict:
    """
    The facts for the plan, computed by the program. Raises ValueError on bad input.

    The request carries each medicine's library ID (from /api/explain). Tiers,
    the combination rule and the count of tier A medicines are worked out here
    and are never taken from the caller or the model.
    """
    days = []
    for item in body.forecast:
        if not _DAY.match(item.day):
            raise ValueError("a day name holds letters only")
        days.append({"day": item.day, "heat_risk": item.heat_risk,
                     "label": HEAT_LABELS[item.heat_risk], "high_f": item.high_f})
    names = [d["day"] for d in days]
    if len(set(names)) != len(names) or body.today not in names:
        raise ValueError("today must be one of the forecast days, and no day may repeat")
    if not _SHORT.match(body.person.called) or not _SHORT.match(body.person.city):
        raise ValueError("a name or place holds letters only")

    lib = library()
    allowed = model_ids()
    rows = []
    for medicine in body.medicines:
        name = _name(medicine.name)
        if name is None:
            raise ValueError("not a medicine name")
        if medicine.id == "NONE" or any(r["standard_name"] == name for r in rows):
            continue
        if medicine.id not in allowed:
            raise ValueError("unknown library ID")
        rows.append({"standard_name": name, "library_id": medicine.id,
                     "tier": lib[medicine.id]["tier"]})
    rows = apply_combination_rule(rows)

    start = names.index(body.today)
    today = days[start]
    peak = max(days[start:], key=lambda d: d["heat_risk"])     # the first day at the highest level
    return {
        "today": {k: today[k] for k in ("day", "heat_risk", "label", "high_f")},
        "peak": {k: peak[k] for k in ("day", "heat_risk", "label")},
        "forecast": days,
        "medicines_needing_extra_care": sum(1 for r in rows if r["tier"] == "A"),
        "tier_a_count": sum(1 for r in rows if r["tier"] == "A"),
        "matched_count": len(rows),
        "flagged_medicine_types": sorted({
            lib[COMBO_ID]["class"] if r.get("tag") else lib[r["library_id"]]["class"] for r in rows
        }),
        "situation": {
            "has_working_ac": body.situation.has_working_ac,
            "lives_alone": body.situation.lives_alone,
            "has_fluid_limit": body.situation.has_fluid_limit,
        },
        "person": {"called": body.person.called, "city": body.person.city,
                   "pronoun": body.person.pronoun},
    }


def allowed_numbers(context: dict) -> set[int]:
    """Every number the push sentence may state: the facts, and nothing else."""
    numbers = {context["tier_a_count"]}
    for day in context["forecast"]:
        numbers.add(day["heat_risk"])
        if day["high_f"] is not None:
            numbers.add(day["high_f"])
    return numbers


def plan_problems(out, context: dict) -> list[tuple[str, str]]:
    """Every reason the program rejects a plan, as (kind, detail). Empty means accepted."""
    if not isinstance(out, dict):
        return [("shape", "reply is not an object")]
    push = out.get("push_text")
    actions = out.get("actions")
    if not isinstance(push, str):
        return [("shape", "push_text")]
    if not isinstance(actions, list) or len(actions) != 3:
        return [("action_count", "a plan has exactly three actions")]
    if not all(isinstance(a, str) for a in actions):
        return [("shape", "actions")]

    fluid = context["situation"]["has_fluid_limit"]
    problems = []
    strings = [("push_text", push, PUSH_MAX_WORDS)]
    strings += [(f"action {i + 1}", a, ACTION_MAX_WORDS) for i, a in enumerate(actions)]
    for where, text, limit in strings:
        text = text.strip()
        if "\n" in text:
            problems.append(("shape", where))
        elif not is_safe(text, has_fluid_limit=fluid):          # §9.4, on every string
            problems.append(("unsafe", where))
        elif word_count(text) > limit:
            problems.append(("too_long", where))
    # A number the facts do not hold is an unsupported statement (E2).
    allowed = allowed_numbers(context)
    if any(int(n) not in allowed for n in _NUMBER.findall(push)):
        problems.append(("number", "push_text"))
    # §9.2: with a fluid limit, one action asks the doctor about fluids.
    if fluid and not any("doctor" in a.lower() and "fluid" in a.lower() for a in actions):
        problems.append(("no_fluid_action", "actions"))
    return problems


def run_plan(app, context: dict) -> dict:
    provider = app.state.provider
    is_sample = provider.name == "sample"
    source = "sample"
    if is_sample:
        out = provider.plan(context)
    else:
        try:
            out = ask_with_one_retry(lambda retry: provider.plan(context, retry=retry),
                                     lambda reply: plan_problems(reply, context), "plan")
            app.state.live_call_succeeded = True
            source = "live"
        except Exception as exc:
            app.state.live_call_succeeded = False
            reason = str(exc) if isinstance(exc, ProviderError) else type(exc).__name__
            log.warning("Live plan not used (%s); the sample plan is returned", reason)
            out = SampleProvider().plan(context)
    if source == "sample":
        problems = plan_problems(out, context)
        if problems:                                  # a handwritten plan must always pass
            raise RuntimeError(f"sample plan failed its own check: {problems}")
    return {
        "source": source,
        "push_text": out["push_text"].strip(),
        "actions": [a.strip() for a in out["actions"]],
        "tier_a_count": context["tier_a_count"],
        "matched_count": context["matched_count"],
    }


@router.post("/api/plan")
def plan(request: Request, body: PlanBody) -> dict:
    try:
        context = build_context(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return run_plan(request.app, context)
