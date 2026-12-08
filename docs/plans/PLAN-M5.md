# PLAN-M5 — End-to-end test, README, and repository check

**Milestone:** M5 · **Spec:** `docs/spec/05-acceptance.md` §15.2 AC1–AC16; `docs/HeatCare-Bob-Build-Brief-v2-20261125.md` §5; `docs/spec/07-requirements.md` FR-D1–D3.

**Done when:** The end-to-end test passes; a teammate with no prior context can run the app from the README alone; `pytest` is green including the new M5 tests; the repository is clean.

**Note (Dec 2 decision):** No hosting and no deployment in this milestone. The app runs locally for the video recording.

---

## 0. What already exists and must not change

| Item | Location | Note |
|---|---|---|
| All API routes | `api/routes/` | No changes |
| Escalation engine | `escalation/engine.py` | No changes |
| Scenario data | `scenario/data.py` | No changes |
| Existing tests | `tests/` | All must continue passing |
| Evidence log | `bob-logs/LOG.md` | Add one final row for M5 session |

---

## 1. Files to create or change

| File | Action | Purpose |
|---|---|---|
| `tests/test_e2e.py` | create | End-to-end test: runs the 13 steps through the API and asserts AC1–AC16 that an API test can assert |
| `README.md` | create | What HeatCare is, setup, env vars, run, test, evaluate, what is simulated, how Bob was used |
| `.env.example` | check | Confirm it lists every env var and no actual key; create if missing |
| `docs/plans/PLAN-M5.md` | create | This file |

No new routes, no new data files. The end-to-end test drives the existing API endpoints directly with `httpx` (FastAPI's `TestClient`).

---

## 2. Data shapes

The end-to-end test uses the same episode and event structures as the unit tests in `tests/test_state_table.py`. The test client is the standard FastAPI `TestClient`; no network calls are made.

```python
# test_e2e.py structure sketch
from fastapi.testclient import TestClient
from api.main import create_app
from api.providers.sample import SampleProvider

client = TestClient(create_app(provider=SampleProvider()))

def test_e2e_default_path():
    # 1. GET /api/scenario — scenario loads
    # 2. POST /api/recognize — 5 named, 1 refused
    # 3. POST /api/explain — combination rule, source field
    # 4–5. Data-only checks (from scenario response)
    # 6. POST /api/plan — push text, 3 actions
    # 7–11. POST /api/escalation/step × n events
    # 12. GET /api/scenario — roster counts
    # 13. POST /api/escalation/step heatrisk_below_3 → EXPIRED
```

---

## 3. Full test list

### `tests/test_e2e.py`

Each test name below maps to one acceptance check (AC) or evaluates one API assertion. Screen-only checks are listed separately and not automated.

**Tests that an API test can assert:**

| Test name | AC | What is asserted |
|---|---|---|
| `test_e2e_scenario_loads` | AC1 | `GET /api/scenario` returns 200; steps list has 13 entries; people keys `rosa` and `walter` present |
| `test_e2e_recognize_refuses_hidden` | AC2 | `POST /api/recognize` with the simulated bottle-6 image returns `standard_name: null` and `refused: true`; none of the 6 results has a hidden name completed |
| `test_e2e_recognize_five_named` | AC2 | The other 5 bottles all return a non-null `standard_name` |
| `test_e2e_plan_no_banned_phrase` | AC3 | `POST /api/plan` with Rosa's scenario (fluid limit, Thursday forecast) returns `push_text` and 3 `actions` where none contain a banned phrase and none say "drink more" |
| `test_e2e_plan_exactly_three_actions` | AC3 | The same response has exactly 3 strings in `actions` |
| `test_e2e_explain_library_id_and_url` | AC4 | Every result with `id != "NONE"` has a non-null `cdc_url` matching `https://` |
| `test_e2e_explain_combination_rule` | AC5 | With furosemide + lisinopril, lisinopril result has `tier: "A"` and `tag: "CDC-COMBO"` |
| `test_e2e_step8_reply_2_primary_alerted` | AC6 | `POST /api/escalation/step` with `elder_reply` reply=2 moves Rosa to PRIMARY_ALERTED |
| `test_e2e_step8_reply_unclear_treated_as_attention` | AC6 | Same call with reply=`"hello"` moves Rosa to PRIMARY_ALERTED |
| `test_e2e_urgent_alert_needs_person_to_close` | AC7 | No single engine event (retry_due, primary_timeout, local_no_pickup) moves Rosa to CONFIRMED |
| `test_e2e_pharmacy_default_counts` | AC8 | `GET /api/scenario` roster shows enrolled=40, confirmed=35, no_response=4, needs_help=1 |
| `test_e2e_pharmacy_no_medicine_list` | AC8 | Roster rows have no field containing medicine names |
| `test_e2e_pharmacy_no_assigned_tasks` | AC8 | Roster rows have no task fields |
| `test_e2e_source_field_present` | AC9 | `recognize`, `explain`, and `plan` responses each carry a `source` field equal to `"sample"` when the sample provider is in use |
| `test_e2e_source_never_live_on_sample` | AC9 | None of the three responses has `source: "live"` when the sample provider is active |
| `test_e2e_step9_ask_elena_one_tap` | AC11 | `POST /api/escalation/step` with `primary_tap_ask` moves to BACKUP_CALLING and returns `call_local_contact_ask` action |
| `test_e2e_step9_local_key_1_schedules_callback` | AC11 | `POST /api/escalation/step` with `local_key` key=1 returns `schedule_callback` action with `schedule_in_minutes: 20` |
| `test_e2e_step10_callback_key_1_confirmed_by_local_contact` | AC11 | `POST /api/escalation/step` with `callback_key` key=1 moves Rosa to CONFIRMED with `closed_by: "local_contact"` |
| `test_e2e_no_timeout_produces_confirmed` | AC12 | A sequence of retry_due → primary_timeout → local_no_pickup × 2 → callback_no_pickup × 2 never reaches CONFIRMED |
| `test_e2e_local_contact_not_called_without_yes` | AC13 | An episode with `has_local_contact: false` returns no `call_local_contact*` action from any engine event |
| `test_e2e_outside_call_window_blocked` | AC14 | An event at 20:30 that would normally trigger row 6 (no primary, has local) moves to NEEDS_PERSON instead |
| `test_e2e_actions_in_timeline` | AC15 | After the Rosa default path (3 engine events), every action name returned appears in `episode.timeline` |
| `test_e2e_branch_table_all_rows` | AC16 | For each of the 7 branch keys in `SCENARIO.roster.branches`, the confirmed + no_response + needs_help sums equal 40, and confirmed_by totals equal confirmed |

**Checks that need a person looking at the screen (not automated):**

| AC | What to verify before recording |
|---|---|
| AC1 | The page loads, the 13 steps advance with Next, Reset returns to step 1 |
| AC2 | The bottle-6 card shows "Name unclear — please type the name" and the caregiver can type sertraline |
| AC4 | Every medicine card in step 3 shows a library ID chip and a "CDC page" link |
| AC8 | The pharmacy panel renders exception rows first; no medicine names visible |
| AC9 | The AI badge in the top-right corner reads `AI: sample results` (or `AI: live` when watsonx is configured) |
| AC10 | The evaluation runner `eval/run.py` produces a results file; the README says how to run it |
| AC11 | Elena's call card shows the correct captions; the callback card appears at 10:29 |
| AC13 | No "Simulated" label is missing on any simulated element |

---

## 4. README outline

The README must let a teammate with no prior context run the project from scratch. Sections in order:

1. **What HeatCare is** — one paragraph: who it helps, what it does, the demo it shows (the 13 steps, Rosa and Walter, the pharmacy view).
2. **Requirements** — Python 3.11+; no other system dependency; no Node.
3. **Setup** — `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.
4. **Environment variables** — table of every variable from `.env.example`: name, purpose, required/optional, default if optional. Note that with no variables the app runs on sample results and says so.
5. **Run the app** — `uvicorn api.main:app --reload`; then open `http://localhost:8000`. One sentence: "The page opens at the demo, already loaded with scenario data."
6. **Run the tests** — `pytest` (all tests); `pytest tests/test_e2e.py` (end-to-end only). Expected output: green, all tests pass.
7. **Run the evaluation** — `python eval/run.py` for the label-reading evaluation; what the results file looks like; that the M1 gate result is in `eval/results/`.
8. **What is simulated** — bullet list matching §3 of the build brief: push alerts, texts, calls, photo capture, the forecast, the pharmacy roster. Each is labeled "Simulated" in the demo.
9. **How IBM Bob was used** — two paragraphs pointing to `bob-logs/LOG.md`. Covers: Bob wrote the plan files, Bob built M0, Claude Code implemented M1–M5 from Bob's plans.
10. **License / attribution** — brief note on synthetic data, no real personal data stored.

---

## 5. Repository check

Before the README is finalized, verify the repository is clean enough to make public:

| Check | How |
|---|---|
| No API key in any tracked file | `grep -r "WATSONX\|sk-\|Bearer " --include="*.py" --include="*.json" --include="*.md" .` — must return only references to variable names, not actual values |
| `.env` is not tracked | `git ls-files .env` must return nothing |
| No recording files | `git ls-files '*.mov' '*.mp4' '*.webm'` must return nothing |
| No real personal data | All names (Rosa, Dana, Elena, Walter) are fictional (confirmed in §11.3: "Illustrative, synthetic data") |
| `.env.example` is committed | `git ls-files .env.example` must return `.env.example` |

---

## 6. Sub-tasks

### E1. End-to-end test file
**Intent:** Assert every acceptance check that can be asserted through the API in a single pytest file.
**Outcomes:** `pytest tests/test_e2e.py` passes (all 24 tests). No live API call is made; the test uses `SampleProvider`.
**Steps:**
1. Create `tests/test_e2e.py` using `FastAPI TestClient` with `SampleProvider`.
2. Write all 24 test functions from §3 in order.
3. Import and use `make_episode` / `make_event` from `conftest.py`.
4. Run `pytest tests/test_e2e.py -v` — all pass.
5. Run `pytest` (full suite) — all pass, no regressions.
**Files:** `tests/test_e2e.py`
**Status:** [ ] pending

---

### E2. README
**Intent:** Let any teammate start the project without asking questions.
**Outcomes:** Every section from §4 is present and accurate. The environment-variables table matches `.env.example` exactly.
**Steps:**
1. Write `README.md` following the outline in §4.
2. Cross-check every env variable name against `.env.example` and `api/settings.py`.
3. Verify all commands run correctly in a fresh `.venv`.
**Files:** `README.md`
**Status:** [ ] pending

---

### E3. Repository check
**Intent:** Confirm the repository is safe to make public.
**Outcomes:** All five checks in §5 pass. No key, no `.env`, no recording, no real personal data in any tracked file.
**Steps:**
1. Run the grep commands from §5.
2. Run `git ls-files` checks.
3. If anything fails, remove or `.gitignore` it and commit.
**Status:** [ ] pending

---

## 7. Test commands

```bash
# End-to-end tests only
pytest tests/test_e2e.py -v

# Full suite (must stay green)
pytest

# Repository check for secrets
grep -rn "WATSONX_API_KEY\s*=" --include="*.py" --include="*.env" .
git ls-files .env
git ls-files '*.mov' '*.mp4'
```

---

## 8. Notes

- The end-to-end test uses `SampleProvider` throughout. It does not need live credentials. This is deliberate: the test must pass without any `.env` configuration.
- AC10 (eval runner produces a results file) is a manual check. The README section on the evaluation explains how to re-run it.
- The video recording is done after all M5 checks pass. Checklist before recording: (1) `pytest` green, (2) README reviewed, (3) repository check green, (4) app starts with `uvicorn api.main:app --reload`, (5) badge reads `AI: sample results` (or `AI: live` with credentials), (6) run the 13 steps once to confirm no console errors.
