"""
api/routes/explain.py — POST /api/explain (§9.2) and its program checks.

The model proposes a library ID and one sentence per medicine. The program
checks every ID and sentence, then adds the tier, the class, the CDC link and
the combination rule itself. If a check fails, the whole request is answered
from the sample provider and labeled "sample" (no mixing, as in M1).
"""

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from api.providers import ProviderError, SampleProvider
from api.routes.recognize import _name
from api.texts import (COMBO_ID, EXPLAIN_MAX_WORDS, NOT_CHECKED_TEXT, NOT_LISTED_TEXT,
                       library, model_ids, word_count)
from rules.combination import apply_combination_rule
from rules.safety import is_safe

router = APIRouter()
log = logging.getLogger("heatcare.explain")

# G-19 (decided): 1 to 20 confirmed names in one request.
MAX_NAMES = 20


class ExplainBody(BaseModel):
    medicines: list[str]


def clean_names(values: list) -> list[str]:
    """Lowercase generic names, in order, without repeats. Raises ValueError on a bad name."""
    names = []
    for value in values:
        name = _name(value)
        if name is None:
            raise ValueError("not a medicine name")
        if name not in names:
            names.append(name)
    return names


def explain_problems(out, names: list[str]) -> list[tuple[str, str]]:
    """
    Every reason the program rejects a provider's reply, as (kind, detail).
    An empty list means the reply is accepted. Details never contain model text.
    """
    results = out.get("results") if isinstance(out, dict) else None
    if not isinstance(results, dict):
        return [("shape", "results is not an object")]
    if set(results) != set(names):
        # A medicine was left out or one was invented (E2).
        return [("names", "the reply does not cover exactly the medicines sent")]
    problems = []
    allowed = model_ids()
    for name in names:
        entry = results[name]
        if not isinstance(entry, dict):
            problems.append(("shape", name))
            continue
        library_id = entry.get("id")
        if library_id == "NONE":
            continue                      # the sentence is replaced by the fixed text
        if library_id == COMBO_ID:
            problems.append(("combo_id", name))      # only the program applies the combination
            continue
        if library_id not in allowed:
            problems.append(("unknown_id", name))    # an ID that does not exist (E2)
            continue
        text = entry.get("x")
        if not isinstance(text, str) or "\n" in text.strip():
            problems.append(("shape", name))
        elif not is_safe(text.strip(), has_fluid_limit=True):
            # §9.2: an explanation says nothing about drinking more, for anyone.
            problems.append(("unsafe", name))
        elif word_count(text) > EXPLAIN_MAX_WORDS:
            problems.append(("too_long", name))
    return problems


def _sentence(text: str) -> str:
    """The model's sentence, ending with a full stop (the Dec 2 live replies had none)."""
    text = text.strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def build_results(raw_results: dict, names: list[str], from_sample: bool = False) -> dict:
    """
    Add what only the program may add: tier, class, CDC link, combination rule.

    Only the sample provider can mark a medicine "not checked"; a model cannot.
    """
    lib = library()
    rows = []
    for name in names:
        entry = raw_results[name]
        library_id = entry["id"]
        if library_id == "NONE":
            checked = not (from_sample and entry.get("checked") is False)
            rows.append({
                "standard_name": name, "library_id": "NONE", "tier": "none",
                "class": None, "cdc_url": None, "checked": checked,
                "x": NOT_LISTED_TEXT if checked else NOT_CHECKED_TEXT,
            })
        else:
            item = lib[library_id]
            rows.append({
                "standard_name": name, "library_id": library_id, "tier": item["tier"],
                "class": item["class"], "cdc_url": item["cdc_url"], "checked": True,
                "x": _sentence(entry["x"]),
            })
    rows = apply_combination_rule(rows)           # the program, never the model
    combo_note = lib[COMBO_ID]["effect"].rstrip(".") + "."
    results = {}
    for row in rows:
        result = {
            "id": row["library_id"], "class": row["class"], "tier": row["tier"],
            "x": row["x"], "cdc_url": row["cdc_url"], "checked": row["checked"],
        }
        if row.get("tag"):
            result["tag"] = row["tag"]
            result["combo_note"] = combo_note     # from the library, not generated
        results[row["standard_name"]] = result
    return results


def counts(results: dict) -> dict:
    return {
        "tier_a_count": sum(1 for r in results.values() if r["tier"] == "A"),
        "matched_count": sum(1 for r in results.values() if r["id"] != "NONE"),
    }


def ask_with_one_retry(call, problems_of, what: str) -> dict:
    """
    Call the live provider and check the reply (PLAN-M2 R5).

    A reply whose only fault is length gets exactly one retry. Any other fault,
    or a second failure, raises ProviderError so the caller answers from sample.
    """
    out = call(False)
    problems = problems_of(out)
    if problems and all(kind == "too_long" for kind, _ in problems):
        log.info("%s reply was too long; retrying once", what)
        out = call(True)
        problems = problems_of(out)
    if problems:
        kinds = ", ".join(sorted({kind for kind, _ in problems}))
        raise ProviderError(f"{what} reply rejected by the program check: {kinds}")
    return out


def run_explain(app, names: list[str]) -> dict:
    provider = app.state.provider
    is_sample = provider.name == "sample"
    source = "sample"
    if is_sample:
        out = provider.explain(names)
    else:
        try:
            out = ask_with_one_retry(lambda retry: provider.explain(names, retry=retry),
                                     lambda reply: explain_problems(reply, names), "explain")
            app.state.live_call_succeeded = True
            source = "live"
        except Exception as exc:
            app.state.live_call_succeeded = False
            reason = str(exc) if isinstance(exc, ProviderError) else type(exc).__name__
            log.warning("Live explain not used (%s); the whole request is answered from sample", reason)
            out = SampleProvider().explain(names)
    if source == "sample":
        problems = explain_problems(out, names)
        if problems:                                  # a handwritten result must always pass
            raise RuntimeError(f"sample explain failed its own check: {problems}")
    results = build_results(out["results"], names, from_sample=(source == "sample"))
    return {"source": source, "results": results, **counts(results)}


@router.post("/api/explain")
def explain(request: Request, body: ExplainBody) -> dict:
    if not 1 <= len(body.medicines) <= MAX_NAMES:
        raise HTTPException(status_code=400, detail=f"Send 1 to {MAX_NAMES} medicine names")
    try:
        names = clean_names(body.medicines)
    except ValueError:
        raise HTTPException(status_code=400, detail="A medicine name may hold only letters, spaces and hyphens")
    return run_explain(request.app, names)
