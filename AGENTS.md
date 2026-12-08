# AGENTS.md

This file provides guidance to agents when working with code in this repository.

## Where things are

- Specification: `docs/spec/` (extracted word-for-word from the PRD; if `docs/spec/` and the PRD ever differ, the PRD wins)
- Build plan: `docs/HeatCare-Bob-Build-Brief-v2-20261125.md`
- Standing project rules: `docs/PROJECT-RULES.md`
- Unanswered spec questions: `docs/GUESSES.md` (write here instead of deciding silently)
- Evidence log: `bob-logs/LOG.md` (fill in one row per Bob session after the session)
- Prompt files: `prompts/` (one plan prompt + one build prompt per milestone, M0–M5)

## Stack

- **Language / framework:** Python 3.11+, FastAPI, pytest
- **Front end:** Plain HTML + CSS + JS; no build step; served as static files by FastAPI
- **AI models:** IBM Granite (Vision for `recognize`; instruct for `explain` and `plan`); confirm model IDs before M1 (open decision D1)
- **Providers:** `watsonx` and `sample`; with no credentials the app runs on `sample`

## Commands

```bash
pytest                     # run all tests (required before marking any task done)
pytest tests/test_foo.py   # run a single test file
pytest -k "test_row_3"     # run a single test by name
uvicorn api.main:app --reload   # start the API (once api/ exists)
```

## Project rules (from docs/PROJECT-RULES.md)

1. The files in `docs/spec/` are the specification. Build exactly what they say. Do not add features.
2. When the spec does not answer a question, do not decide silently. Add the question and your assumption to `docs/GUESSES.md` and say so in your summary.
3. Every change comes with tests. Run `pytest` before you say a task is done, and report the result.
4. The escalation engine is a pure function with no I/O. Its state table is data. Never replace the table with hand-written branches.
5. No path may end in CONFIRMED without a person: the older adult, the family caregiver, the local contact or the pharmacist.
6. Every message to an older adult or a local contact is a fixed template from `docs/spec/01-escalation.md`. Never generate or reword them. Any change to a template re-runs the privacy tests.
7. A partly hidden or unreadable medicine name is never completed by the system.
8. Every AI call goes through the provider interface. Every AI response carries `source: live` or `source: sample`. A sample result is never labeled live.
9. Generated text must pass the safety check in `docs/spec/02-ai-layer.md` or be replaced by the labeled sample.
10. All people, medicines, rosters and weather are synthetic. Store no real personal data.
11. Secrets come from environment variables. Never write a key into a file that is committed.
12. Everything simulated in the interface carries a "Simulated" label.
13. HeatCare gives no dosing, stop or start advice, and never contacts emergency services.

## Critical non-obvious patterns

- **Escalation engine:** `step(episode, event) → (episode, actions)` in `escalation/`. Pure function, no I/O. The state table (§8.3, 35 rows: 1–31 plus 8a, 21a, 23a, 27a) is data — never nested `if` statements. Each row is exactly one pytest test case (E9 requires all pass).
- **`POST /api/escalation/step`** is an extra endpoint not in the PRD's original list — added so the browser can call the tested engine directly.
- **Safety check** (§9.4): reject any generated string ≥ 220 chars, or containing banned phrases like `stop taking`, `skip` (whole word), `take less`, etc. When the person has a fluid limit, also ban `drink more`, `stay hydrated`, etc. On failure, substitute the sample result with `source: "sample"`.
- **Privacy check** (§8.6): every rendered message to a local contact is checked with names masked. Reject on medical vocabulary and on any medicine/class name on file. Because templates are fixed, this check should never fire in production — it exists as a guard against future template edits.
- **`guessed` / `unreadable` in `recognize`:** if either is true, the program forces `standard_name` to null regardless of what the model returned. The caregiver must supply the name manually.
- **Combination rule** runs in code, never the model: if a diuretic is present, any ACE inhibitor or ARB is raised to tier A and tagged `CDC-COMBO`.
- **`source` field** is mandatory on every AI response. Never label `"sample"` as `"live"`.
- **Hard gate E8 (M1):** zero hidden names completed by the system. If this gate fails, do not proceed to front-end work.
- **Demo scenario names:** Rosa (older adult, Dana's mom), Dana (caregiver), Elena (local contact, next-door neighbor), Walter (no family, no local contact), Mesa Community Pharmacy.
- **Pharmacy counts for default branch:** 35 confirmed / 4 no response / 1 needs help (of 40 enrolled). Confirmed-by breakdown: self 26, family 7, local contact 2.
- **Milestone commit pattern:** `git add -A && git commit -m "M0: rules, library, thresholds and escalation engine"`
