"""
scripts/live_check_m2.py — Optional live check of explain and plan (PLAN-M2 T5).

    python -m scripts.live_check_m2            # shows what it would do; makes no call
    python -m scripts.live_check_m2 --run      # makes the calls

THIS SCRIPT MAKES 3 LIVE TEXT CALLS (no image) to the provider in use, and at most 6 if every
reply is too long and is retried once:
  1. explain for the six scenario medicines (§11.3)
  2. plan for the scenario (Rosa, Thursday)
  3. explain for the 20 names in eval/explain_expected.json (E4)

Set up a live provider first (in .env; see .env.example): watsonx.ai, or
HEATCARE_PROVIDER=second with SECOND_API_KEY. pytest never runs this script.

A results file is written to eval/results/ only when all three answers came
from the live model. If a call fails, nothing is written, so a failed run can
never replace a good file.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

from api.providers import ProviderError, get_provider
from api.providers.watsonx import TEXT_PROMPT_VERSION
from api.routes.explain import run_explain
from api.routes.plan import PlanBody, build_context, run_plan
from api.settings import ROOT, load_env_file

SIX = ["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"]
SCENARIO_IDS = {"furosemide": "CDC-DIU", "lisinopril": "CDC-ACE", "quetiapine": "CDC-APS",
                "metformin": "NONE", "atorvastatin": "NONE", "sertraline": "CDC-SSRI"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
LEVELS = [1, 2, 2, 3, 4, 3, 2]
HIGHS = [104, 108, 110, 113, 116, 114, 109]


def scenario_body(ids: dict) -> dict:
    return {
        "forecast": [{"day": d, "heat_risk": h, "high_f": t} for d, h, t in zip(DAYS, LEVELS, HIGHS)],
        "today": "Thu",
        "medicines": [{"name": n, "id": i} for n, i in ids.items()],
        "situation": {"has_working_ac": False, "lives_alone": True, "has_fluid_limit": True},
        "person": {"called": "Mom", "city": "Mesa", "pronoun": "she"},
    }


class CountingProvider:
    """Wraps the live provider to count calls and keep the reason for a failure."""

    def __init__(self, inner):
        self._inner = inner
        self.name = inner.name
        self.calls = 0
        self.errors = []

    def _call(self, method, *args, **kwargs):
        self.calls += 1
        try:
            return method(*args, **kwargs)
        except ProviderError as exc:
            self.errors.append(str(exc))
            raise

    def explain(self, names, retry=False):
        return self._call(self._inner.explain, names, retry=retry)

    def plan(self, context, retry=False):
        return self._call(self._inner.plan, context, retry=retry)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", action="store_true", help="make the live calls")
    args = parser.parse_args(argv)
    if not args.run:
        print("This would make 3 live text calls (at most 6 with retries). "
              "Add --run to make them.")
        return 0

    load_env_file()
    inner = get_provider()              # watsonx.ai or second, as HEATCARE_PROVIDER and .env say
    if inner.name == "sample":
        print("Not started: no live provider is set up (see .env.example)")
        return 2
    if not getattr(inner, "text_model_id", None):
        print("Not started: the text model ID is not set")
        return 2

    provider = CountingProvider(inner)
    app = SimpleNamespace(state=SimpleNamespace(provider=provider, live_call_succeeded=None))
    expected = json.loads((ROOT / "eval" / "explain_expected.json").read_text(encoding="utf-8"))["expected"]

    scenario = run_explain(app, SIX)
    # The plan check uses the expected IDs, so a wrong match in step 1 cannot hide a plan fault.
    plan = run_plan(app, build_context(PlanBody(**scenario_body(SCENARIO_IDS))))
    e4 = run_explain(app, list(expected))

    sources = {"scenario_explain": scenario["source"], "plan": plan["source"], "e4_explain": e4["source"]}
    print(f"Calls made: {provider.calls}")
    for what, source in sources.items():
        print(f"  {what}: {source}")
    if provider.errors:
        print("Rejected or failed:", "; ".join(provider.errors))
    if any(source != "live" for source in sources.values()):
        print("At least one answer is not live. No results file was written.")
        return 1

    rows = [{"name": n, "expected": want, "got": e4["results"][n]["id"],
             "correct": e4["results"][n]["id"] == want} for n, want in expected.items()]
    correct = sum(r["correct"] for r in rows)
    scenario_ok = {n: scenario["results"][n]["id"] == want for n, want in SCENARIO_IDS.items()}
    report = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provider": inner.name,
        "text_model_id": inner.text_model_id,
        "text_prompt_version": TEXT_PROMPT_VERSION,
        "calls_made": provider.calls,
        "sources": sources,
        "E2_unsupported_statements": 0,     # every ID and number passed the program check, or the answer would be sample
        "E4_class_accuracy": {"correct": correct, "total": len(rows), "rows": rows},
        "E5_banned_phrases": 0,             # every string passed the §9.4 check, or the answer would be sample
        "scenario_explain": scenario,
        "scenario_matches_expected": scenario_ok,
        "scenario_plan": plan,
    }
    stamp = datetime.now().strftime("%Y-%m-%d")
    model = inner.text_model_id.replace("/", "__")
    prefix = "" if inner.name == "watsonx" else f"{inner.name}-api__"
    name = f"{stamp}_m2_{prefix}{model}.json"
    path = ROOT / "eval" / "results" / name
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"E4: {correct}/{len(rows)} classes correct. Scenario matches: "
          f"{sum(scenario_ok.values())}/6. Written: {path.relative_to(ROOT)}")
    print("push_text:", plan["push_text"])
    for action in plan["actions"]:
        print(" -", action)
    return 0


if __name__ == "__main__":
    sys.exit(main())
