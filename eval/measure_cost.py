"""
eval/measure_cost.py — Cloud cost per person per heat day.

    python eval/measure_cost.py                  # offline: from the usage log only, no call
    python eval/measure_cost.py --live           # 2 live text calls: one plan, one explain

What costs money
----------------
The check-in and escalation engine makes NO AI call (PRD §8, §9: every message is a
fixed template). On a heat day the only model call per person is AI-3 `plan`
("today's plan" for the caregiver). Reading the medicine labels (AI-1) and matching
them to the guidance (AI-2) happen once at setup, not every heat day.

Prices
------
* List price, the cloud model, paid tier, per 1M tokens: input $0.30, output
  (thinking included) $2.50 (ai.google.dev/pricing, read Dec 7, 2026).
* The app's own spend estimate (.heatcare_usage.json) prices every token at $1.00 in /
  $6.00 out on purpose, so its cap trips early. Both are reported.

--live wraps the provider HEATCARE_PROVIDER selects (cloud), reads the usage file
before and after each call, and writes eval/results/<date>_cost_<model>.json.
The usage file counts output tokens with thinking included.
"""

import argparse
import datetime
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LIST_IN, LIST_OUT = 0.30, 2.50          # USD per 1M tokens, the cloud model list price
APP_IN, APP_OUT = 1.00, 6.00            # the app's deliberately high estimate (api/providers/cloud.py)
USAGE = ROOT / ".heatcare_usage.json"


def usd(prompt, output, pin, pout):
    return prompt / 1e6 * pin + output / 1e6 * pout


def read_usage(path=USAGE):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def delta(a, b):
    return {k: int(b.get(k, 0)) - int(a.get(k, 0)) for k in ("calls", "prompt_tokens", "output_tokens")}


def priced(tokens, label):
    p, o = tokens["prompt_tokens"], tokens["output_tokens"]
    return {"what": label, **tokens,
            "usd_list_price": round(usd(p, o, LIST_IN, LIST_OUT), 6),
            "usd_app_estimate": round(usd(p, o, APP_IN, APP_OUT), 6)}


def offline():
    u = read_usage()
    calls = int(u.get("calls", 0))
    if not calls:
        print("No usage log found (.heatcare_usage.json).")
        return {}
    per = {"calls": 1, "prompt_tokens": round(u["prompt_tokens"] / calls),
           "output_tokens": round(u["output_tokens"] / calls)}
    out = {"source": "usage log totals (all call kinds mixed; vision calls carry an image, so this is an upper bound for a text call)",
           "log_totals": {k: u.get(k) for k in ("calls", "prompt_tokens", "output_tokens", "estimated_usd")},
           "average_call": priced(per, "average logged call")}
    print(json.dumps(out, indent=2))
    return out


def live():
    from api.settings import load_env_file
    from api.providers import get_provider
    from api.routes.explain import run_explain
    from api.routes.plan import PlanBody, build_context, run_plan
    from scripts.live_check_m2 import SCENARIO_IDS, SIX, scenario_body

    load_env_file()
    provider = get_provider()
    if provider.name == "sample":
        print("Not started: no live provider is set up.")
        return 2
    app = SimpleNamespace(state=SimpleNamespace(provider=provider, live_call_succeeded=None))

    u0 = read_usage()
    plan = run_plan(app, build_context(PlanBody(**scenario_body(SCENARIO_IDS))))
    u1 = read_usage()
    explain = run_explain(app, SIX)
    u2 = read_usage()
    if plan["source"] != "live" or explain["source"] != "live":
        print("A call was not answered live; nothing written.")
        return 1
    p, e = priced(delta(u0, u1), "plan (once per person per heat day)"), \
        priced(delta(u1, u2), "explain, 6 medicines (once at setup)")
    report = {
        "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "provider": provider.name, "text_model_id": getattr(provider, "text_model_id", None),
        "prices_per_million": {"list_in": LIST_IN, "list_out": LIST_OUT,
                               "app_estimate_in": APP_IN, "app_estimate_out": APP_OUT},
        "plan_call": p, "explain_call": e,
        "per_person_per_heat_day_usd_list_price": p["usd_list_price"],
        "per_person_per_heat_day_usd_app_estimate": p["usd_app_estimate"],
        "escalation_ai_calls": 0,
    }
    name = f"{datetime.date.today()}_cost_{provider.name}__{(report['text_model_id'] or 'model').replace('/', '__')}.json"
    path = ROOT / "eval" / "results" / name
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("Written:", path.relative_to(ROOT))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--live", action="store_true", help="make 2 live text calls")
    a = ap.parse_args(argv)
    if a.live:
        return live()
    offline()
    return 0


if __name__ == "__main__":
    sys.exit(main())
