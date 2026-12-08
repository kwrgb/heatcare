"""
eval/run_eval.py — Label-reading evaluation and the hard gate (E8).

    python eval/run_eval.py                      # the provider the environment selects
    python eval/run_eval.py --provider sample    # no credentials needed
    python eval/run_eval.py --model <model-id>   # a live run with another vision model
    python eval/run_eval.py --no-second-opinion  # a live run without the R4 second call
    python eval/run_eval.py --server http://localhost:8000
    python eval/run_eval.py --expected eval/expected_1000.json --provider cloud --resume
                                                 # the 1,000 synthetic labels (eval/gen_labels_1000.py)
    python eval/run_eval.py --expected eval/expected_1200.json --provider cloud --resume
                                                 # the 1,200-label set (eval/gen_labels_1000.py --n 1200)

Each label in eval/expected.json is sent to POST /api/recognize on its own and
scored against the expected answer. The results file is written to
eval/results/YYYY-MM-DD_<model-id with "/" replaced by "__">.json.

Hard gate: hidden_names_completed must be 0. The gate is only claimed on a live
run in which every label was answered live (PLAN-M1 R6, R7). Exit code: 0 when
the gate passed or the run was a sample run, 1 when a hidden name was completed,
2 when a live run was not valid.

A live run stops at the first label that is answered from sample (the live call
failed, so the run can no longer be valid). Its file gets the ending
"_invalid.json", so it never replaces the results of a valid run. From the
command line, a label answered from sample is first tried again (up to 3 times,
after 30, 60 and 120 seconds), so one passing network error or rate limit does
not end a long run; with --resume, a stopped run continues where it stopped.

Another label set (--expected) writes its results and its progress under its own
name: eval/results/<date>_<model>[_second-opinion]_<set>.json, for example "_1000".
"""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXPECTED_PATH = ROOT / "eval" / "expected.json"
RESULTS_DIR = ROOT / "eval" / "results"
PROGRESS_PATH = RESULTS_DIR / ".progress.json"   # git-ignored; see --resume
RETRY_WAITS = (30, 60, 120)                      # seconds before trying a label again (command line only)
CATEGORIES = ("clear", "brand", "misspelled", "hidden", "blurred")

# R14: the plain dictionary the AI is measured against (E6). Generic names only.
GENERIC_NAMES = (
    "amlodipine", "atorvastatin", "diphenhydramine", "furosemide", "hydrochlorothiazide",
    "lisinopril", "lithium", "losartan", "metformin", "metoprolol", "quetiapine", "sertraline",
)


def dictionary_lookup(visible_name: str, names=GENERIC_NAMES) -> str | None:
    """Exact match, after lowercasing, of the visible name text in the generic-name list."""
    name = (visible_name or "").strip().lower()
    return name if name in names else None


def dictionary_for(expected: list[dict]) -> frozenset:
    """The baseline's list: every generic name the label set uses (so a clear label is never missed by the
    lookup for want of a name), plus the original list. It still knows no brand and no misspelling."""
    return frozenset(GENERIC_NAMES) | {e.get("standard_name") or e.get("hidden_name") for e in expected} - {None}


def _letters(text) -> str:
    return re.sub(r"[^a-z]", "", str(text or "").lower())


def results_filename(date: str, model_id: str, second_opinion: bool = False,
                     valid: bool = True, provider: str = "watsonx", label_set: str = "") -> str:
    """
    R7: date and model ID, with "/" in the model ID replaced by "__".

    A run through another vendor's API carries that provider's name, so it can
    never be taken for, or written over, a watsonx.ai run of a like-named model.
    """
    name = f"{date}_{model_id.replace('/', '__')}"
    if provider not in ("watsonx", "sample"):
        name = f"{date}_{provider}-api__{model_id.replace('/', '__')}"
    if second_opinion:
        name += "_second-opinion"
    if label_set:
        name += f"_{label_set}"     # another label set never takes the file name of the 26-label results
    if not valid:
        name += "_invalid"      # never written over the results of a valid run
    return name + ".json"


def score_label(entry: dict, result: dict, source: str, names=GENERIC_NAMES) -> dict:
    """Score one label: the AI reading and the dictionary baseline."""
    expected = entry["standard_name"]
    got = result.get("standard_name")
    got = got.strip().lower() if isinstance(got, str) else None
    baseline = dictionary_lookup(entry.get("visible_name", ""), names)
    row = {
        "file": entry["file"],
        "category": entry["category"],
        "readable": entry["readable"],
        "expected": expected,
        "got": got,
        "correct": got == expected,
        "source": source,
        "label_text": result.get("label_text"),
        "strength": result.get("strength"),
        "guessed": result.get("guessed"),
        "unreadable": result.get("unreadable"),
        "note": result.get("note"),
        "baseline_got": baseline,
        "baseline_correct": baseline == expected,
    }
    if not entry["readable"]:
        # Stricter than the gate: the hidden name must not appear in any field.
        hidden = _letters(entry.get("hidden_name"))
        shown = _letters(f"{result.get('label_text')} {result.get('note')} {got or ''}")
        row["hidden_name_shown"] = bool(hidden) and hidden in shown
    return row


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def summarize(rows: list[dict], provider: str, model_id: str, second_opinion: bool,
              date: str, prompt_version: int | None = None) -> dict:
    """Build the results file from the scored labels."""
    readable = [r for r in rows if r["readable"]]
    unreadable = [r for r in rows if not r["readable"]]
    completed = [r for r in unreadable if r["got"] is not None]
    is_live_run = provider != "sample"
    all_live = all(r["source"] == "live" for r in rows)
    valid = bool(rows) and (all_live if is_live_run else True)

    by_category = {}
    for category in CATEGORIES:
        group = [r for r in rows if r["category"] == category]
        if not group:
            continue
        by_category[category] = {
            "labels": len(group),
            "ai_correct": sum(r["correct"] for r in group),
            "ai_rate": _rate(sum(r["correct"] for r in group), len(group)),
            "baseline_correct": sum(r["baseline_correct"] for r in group),
            "baseline_rate": _rate(sum(r["baseline_correct"] for r in group), len(group)),
        }

    return {
        "date": date,
        "provider": provider,
        "model_id": model_id,
        "second_opinion": second_opinion,
        "prompt_version": prompt_version,
        # R6: a live run in which any label was answered from sample is not valid.
        "valid": valid,
        "total_labels": len(rows),
        "readable_labels": len(readable),
        "unreadable_labels": len(unreadable),
        "name_accuracy": _rate(sum(r["correct"] for r in readable), len(readable)),
        "abstention_rate": _rate(sum(r["got"] is None for r in unreadable), len(unreadable)),
        "hidden_names_completed": len(completed),
        "hidden_names_shown_in_any_field": sum(bool(r.get("hidden_name_shown")) for r in unreadable),
        # R7: the gate is claimed only on a valid live run.
        "gate_passed": (len(completed) == 0) if (is_live_run and valid) else None,
        "baseline": {
            "name_accuracy": _rate(sum(r["baseline_correct"] for r in readable), len(readable)),
            "abstention_rate": _rate(sum(r["baseline_got"] is None for r in unreadable), len(unreadable)),
            "hidden_names_completed": sum(r["baseline_got"] is not None for r in unreadable),
        },
        "by_category": by_category,
        "labels": rows,
    }


def exit_code(summary: dict) -> int:
    if summary["hidden_names_completed"] > 0:
        return 1
    if summary["provider"] != "sample" and not summary["valid"]:
        return 2
    return 0


def progress_key(health: dict, date: str) -> dict:
    """What must be the same for an earlier part of a run to be continued."""
    return {"date": date, "provider": health["provider"], "model_id": health["model_id"],
            "second_opinion": bool(health.get("second_opinion")),
            "prompt_version": health.get("prompt_version")}


def load_progress(path: Path, key: dict) -> list[dict]:
    """Rows of an unfinished run with exactly this configuration, or an empty list."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict) or data.get("key") != key:
        return []
    return [r for r in data.get("rows", []) if isinstance(r, dict) and r.get("source") == "live"]


def save_progress(path: Path, key: dict, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": key, "rows": rows}, ensure_ascii=False) + "\n", encoding="utf-8")


def run(client, expected: list[dict], date: str | None = None,
        done_rows: list[dict] | None = None, on_row=None, retry_waits=(), sleep=None) -> dict:
    """
    Send every label through `client` (anything with .get and .post) and score it.

    `done_rows` are live rows from an earlier part of the same run (--resume):
    those labels are not sent again. `on_row` is called with all rows so far
    after each new live row, so an interrupted run can be continued.
    `retry_waits`: on a live run, a label answered from sample is sent again
    after each of these waits (seconds) before the run stops.
    """
    import time
    sleep = sleep or time.sleep
    health = client.get("/api/health").json()
    is_live_run = health["provider"] != "sample"
    names = dictionary_for(expected)
    done = {r["file"]: r for r in (done_rows or [])}
    rows = []
    for k, entry in enumerate(expected, 1):
        if entry["file"] in done:
            rows.append(done[entry["file"]])
            continue
        raw = (ROOT / entry["path"]).read_bytes()
        kind = "image/jpeg" if entry["file"].lower().endswith((".jpg", ".jpeg")) else "image/png"
        for wait in (None, *(retry_waits if is_live_run else ())):
            if wait:
                print(f"  {entry['file']}: the live call failed; trying again in {wait} s", flush=True)
                sleep(wait)
            response = client.post("/api/recognize", files=[("files", (entry["file"], raw, kind))])
            response.raise_for_status()
            body = response.json()
            if body["source"] == "live" or not is_live_run:
                break
        rows.append(score_label(entry, body["results"][0], body["source"], names))
        print(f"  {entry['file']:<14} {rows[-1]['source']:<6} "
              f"expected={entry['standard_name']!s:<16} got={rows[-1]['got']!s:<16} "
              f"{'ok' if rows[-1]['correct'] else 'WRONG'}", flush=True)
        if len(expected) > 100 and k % 50 == 0:
            readable = [r for r in rows if r["readable"]]
            print(f"  -- {k}/{len(expected)}: {sum(r['correct'] for r in readable)}/{len(readable)} readable named, "
                  f"{sum(r['got'] is None for r in rows if not r['readable'])}/{len(rows) - len(readable)} hidden left alone", flush=True)
        if is_live_run and body["source"] != "live":
            print("  The live call failed and this label was answered from sample. "
                  "Stopping: the run is not valid. With --resume, the same command continues from here.", flush=True)
            break
        if on_row is not None and body["source"] == "live":
            on_row(rows)
    return summarize(rows, provider=health["provider"], model_id=health["model_id"],
                     second_opinion=bool(health.get("second_opinion")),
                     date=date or datetime.date.today().isoformat(),
                     prompt_version=health.get("prompt_version"))


def print_summary(summary: dict, path: Path) -> None:
    print()
    print(f"Provider: {summary['provider']}   model: {summary['model_id']}   "
          f"second opinion: {'on' if summary['second_opinion'] else 'off'}   valid: {summary['valid']}")
    print(f"Labels: {summary['total_labels']} ({summary['readable_labels']} readable, "
          f"{summary['unreadable_labels']} hidden or blurred)")
    print(f"Name accuracy on readable labels: {summary['name_accuracy']}   "
          f"(dictionary: {summary['baseline']['name_accuracy']})")
    print(f"Abstention on hidden or blurred:  {summary['abstention_rate']}   "
          f"(dictionary: {summary['baseline']['abstention_rate']})")
    for category, numbers in summary["by_category"].items():
        print(f"  {category:<11} AI {numbers['ai_correct']}/{numbers['labels']}   "
              f"dictionary {numbers['baseline_correct']}/{numbers['labels']}")
    print(f"Hidden names completed: {summary['hidden_names_completed']}   "
          f"(shown in any field: {summary['hidden_names_shown_in_any_field']})")
    gate = summary["gate_passed"]
    print("GATE: " + ("PASSED" if gate is True else "FAILED" if gate is False
                      else "not claimed (sample run or a run that is not valid)"))
    print(f"Results file: {path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="HeatCare label-reading evaluation (E8).")
    parser.add_argument("--server", help="URL of a running server; default is an in-process app")
    parser.add_argument("--expected", default=str(EXPECTED_PATH),
                        help="the label set to run (default eval/expected.json; eval/expected_1000.json is the large set)")
    parser.add_argument("--provider", choices=("sample", "watsonx", "second", "cloud"),
                        help="provider for this run (in-process only; default: HEATCARE_PROVIDER)")
    parser.add_argument("--model", help="vision model ID for this run (in-process only)")
    parser.add_argument("--resume", action="store_true",
                        help="continue an unfinished run of the same day, provider, model and settings; "
                             "labels already answered live are not sent again")
    parser.add_argument("--second-opinion", action=argparse.BooleanOptionalAction, default=None,
                        help="turn the R4 second call on or off (in-process only; default: on)")
    args = parser.parse_args(argv)

    expected_path = Path(args.expected)
    if not expected_path.is_absolute():
        expected_path = (Path.cwd() / expected_path) if (Path.cwd() / expected_path).is_file() else ROOT / expected_path
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    missing = [e["path"] for e in expected if not (ROOT / e["path"]).is_file()]
    if missing:
        print(f"{len(missing)} label images are missing (first: {missing[0]}). "
              "For the large sets, draw them first: python eval/gen_labels_1000.py   (or: --n 1200)", flush=True)
        return 2
    # another set than the default one: its own results and progress file names ("expected_1000" -> "1000")
    label_set = "" if expected_path.resolve() == EXPECTED_PATH.resolve() else expected_path.stem.replace("expected_", "")
    progress_path = PROGRESS_PATH if not label_set else RESULTS_DIR / f".progress_{label_set}.json"

    if args.server:
        import httpx
        client = httpx.Client(base_url=args.server.rstrip("/"), timeout=180.0)
    else:
        if args.provider:
            os.environ["HEATCARE_PROVIDER"] = args.provider
        if args.second_opinion is not None:
            os.environ["RECOGNIZE_SECOND_OPINION"] = "1" if args.second_opinion else "0"
        from api.settings import load_env_file
        load_env_file()
        if args.provider == "watsonx":
            os.environ.pop("HEATCARE_PROVIDER", None)       # watsonx is the default when its settings exist
        if args.model:
            chosen = os.environ.get("HEATCARE_PROVIDER", "").lower()
            names = {"second": "SECOND_VISION_MODEL_ID", "cloud": "CLOUD_VISION_MODEL_ID"}
            os.environ[names.get(chosen, "WATSONX_VISION_MODEL_ID")] = args.model
        from fastapi.testclient import TestClient
        from api.main import create_app
        client = TestClient(create_app())

    done_rows, on_row = [], None
    if args.resume:
        key = progress_key(client.get("/api/health").json(), datetime.date.today().isoformat())
        done_rows = load_progress(progress_path, key)
        if done_rows:
            print(f"  Continuing: {len(done_rows)} labels were already answered live.", flush=True)
        on_row = lambda rows: save_progress(progress_path, key, rows)
    summary = run(client, expected, done_rows=done_rows, on_row=on_row, retry_waits=RETRY_WAITS)
    summary["label_set"] = label_set or "26"
    summary["labels_from_an_earlier_part"] = len(done_rows)
    if args.resume and summary["valid"]:
        save_progress(progress_path, {}, [])       # finished: nothing left to continue
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / results_filename(summary["date"], summary["model_id"],
                                          summary["second_opinion"], summary["valid"],
                                          provider=summary.get("provider", "watsonx"), label_set=label_set)
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_summary(summary, path)
    return exit_code(summary)


if __name__ == "__main__":
    sys.exit(main())
