# PLAN-M3 — Front end and scenario engine

**Milestone:** M3 · **Spec:** `docs/spec/01-escalation.md` §8; `docs/spec/03-demo-scenario.md` §11; `docs/spec/05-acceptance.md` §15.2 AC1, AC6, AC7, AC9, AC11, AC13, AC14, AC15; `docs/spec/06-ui.md` §13; `docs/spec/07-requirements.md` FR-E1–E14, FR-D1–D4.

**Done when:** All 13 steps run in order from a clean reset with no errors; all P1 branches work; `pytest` is green (571 existing tests pass, plus the new M3 tests).

**Guesses raised:** G-26 through G-28 — see `docs/GUESSES.md`.

**Version 2 (Dec 2).** Sections 1 to 4 are Bob's plan as written. Section 0a holds the review decisions; where it differs from Bob's text, section 0a wins. Section 5 reports what was built. Review and build by Claude in the claude.ai project, not by Bob.

---

## 0a. Review decisions (Claude, Dec 2) — these override the sections below

**G-26 changed, G-27 approved, G-28 approved.** Details in `docs/GUESSES.md`.

| # | Bob's plan | Decision | Why |
|---|---|---|---|
| R1 | `GET /api/scenario` returns the message texts as its own strings | The scenario holds **no copy of any message**. `POST /api/escalation/step` adds to every action the text rendered from `escalation/templates.py` | One copy of every fixed text; the browser cannot drift from §8.5 |
| R2 | The route is a one-line wrapper | The route also runs the §8.6 privacy check on every text addressed to the local contact and fails rather than send one that does not pass | G8 must hold at the last point before a person hears the text |
| R3 | The roster is fixed data in the scenario | `POST /api/pharmacy/roster` builds Rosa's and Walter's rows, their timelines and the counts **from the two episodes**; the other 38 people are fixed | §14: every view reads the same episode. This also covers the core of M4 and every row of the counts-by-branch table |
| R4 | Six images are created in `scenario/images/` (G-26) | The browser posts the six images that already exist in `web/assets/` and that the evaluation reads | One set of bottles |
| R5 | Walter's unanswered 10:00 call sends `elder_call_unanswered` | It does not: that event moves him to NEEDS_PERSON at once (row 10). At 10:00 the call is shown as unanswered; `retry_due` at 12:00 (row 8a) and then `elder_call_unanswered` (row 10) follow the spec | The engine's rows, checked by running it |
| R6 | Panels in five files, each with `init()` and `render(state)` | Three files: `web/app.js` (the 13 steps and the controls), `web/panels.js` (drawing), `web/style.css`. Step 12 switches to the pharmacy view (G-28) | Less code to keep in step; the split by person is kept inside `panels.js` |
| R7 | — | **Found while wiring the texts: the M0 templates used the subject pronoun everywhere** ("ask she to knock", "saw she", "call she back", "she's OK." at the start of a sentence). Fixed in `escalation/templates.py` with derived forms; the episode shape is unchanged | §8.5 wording. M0's tests rendered the templates but never compared them with the spec text |
| R8 | Model output is rendered by the panels | Every text from the API or a model is written with `textContent`, never as HTML | A model's sentence must not be able to inject markup |

---

---

## 0. What already exists and must not change

| Item | Location | Note |
|---|---|---|
| Escalation engine | `escalation/engine.py` | `step(episode, event)` pure function — no changes |
| Templates | `escalation/templates.py` | Fixed texts — no changes |
| All existing routes | `api/routes/` recognize, explain, plan, health | No changes |
| Provider interface | `api/providers/` | No changes |
| App factory | `api/main.py` | Add two new routers and mount `web/` |
| Episode/event shapes | `conftest.py` `make_episode` / `make_event` | No changes; scenario engine uses same shapes |
| All 571 existing tests | `tests/` | All must continue passing |

---

## 1. Files to create or change

| File | Action | Purpose |
|---|---|---|
| `api/routes/escalation.py` | create | `POST /api/escalation/step` — stateless wrapper around `step()` |
| `api/routes/scenario.py` | create | `GET /api/scenario` — returns all fixed demo data |
| `api/main.py` | change | Register the two new routers |
| `scenario/data.py` | create | Canonical Python module holding all fixed scenario data (people, forecast, medicines, roster, templates, the 13 steps) |
| `web/index.html` | create | Single-page shell: stage, panels, control bar |
| `web/style.css` | create | Dark stage, heat-reactive accent color, device skins, responsive layout |
| `web/app.js` | create | Scenario engine: step sequencer, API calls, DOM updates |
| `web/panels/caregiver.js` | create | Caregiver app panel: medicine cards, alert card, action list, status lines |
| `web/panels/rosa.js` | create | Rosa's phone panel: messages bubbles |
| `web/panels/elena.js` | create | Elena's call card: live captions, keypad |
| `web/panels/walter.js` | create | Walter's call card: waveform, press-1 / no-answer |
| `web/panels/controls.js` | create | Demo control bar: Next, Play all / Pause, Branches, Reset |
| `tests/test_escalation_route.py` | create | Tests for `POST /api/escalation/step` |
| `tests/test_scenario_route.py` | create | Tests for `GET /api/scenario` |
| `tests/test_scenario_steps.py` | create | Tests for the 13-step default path and P1 branches through the API |
| `docs/plans/PLAN-M3.md` | create | This file |
| `docs/GUESSES.md` | change | Add G-26 through G-28 |

---

## 2. Data shapes

### 2.1 `POST /api/escalation/step` — request

```json
{
  "episode": {
    "person_id": "rosa",
    "date": "2026-07-10",
    "has_primary": true,
    "has_local_contact": true,
    "channel": "text",
    "state": "AWAITING_ELDER",
    "reason": "",
    "closed_by": null,
    "backup_call_attempts": 0,
    "elder_contacts_today": 1,
    "primary_timer_started_at": null,
    "backup_timer_started_at": null,
    "pending_backup_call": false,
    "ask_button_used": false,
    "local_contact_asked": false,
    "names": {"elder": "Rosa", "primary": "Dana", "contact": "Elena", "pronoun": "she", "possessive": "her"},
    "medicines_on_file": ["furosemide", "lisinopril"],
    "has_fluid_limit": true,
    "inside_call_window": true,
    "event_ids_seen": [],
    "timeline": []
  },
  "event": {
    "id": "evt-001",
    "name": "elder_reply",
    "time": "2026-07-10T10:07:00",
    "payload": {"reply": "2"}
  }
}
```

### 2.2 `POST /api/escalation/step` — response

```json
{
  "episode": { "...updated episode dict..." },
  "actions": [
    {"name": "auto_reply_211", "recipient": "elder", "template_key": "auto_reply_2", "params": {}, "schedule_in_minutes": null},
    {"name": "urgent_alert_primary", "recipient": "primary", "template_key": "urgent_alert_primary", "params": {}, "schedule_in_minutes": null},
    {"name": "start_primary_timer", "recipient": "primary", "template_key": "start_primary_timer", "params": {}, "schedule_in_minutes": null}
  ]
}
```

### 2.3 `GET /api/scenario` — response (abbreviated)

```json
{
  "people": {
    "rosa": {"name": "Rosa", "age": 78, "city": "Mesa AZ 85201", "channel": "text", "has_primary": true, "has_local_contact": true, "has_fluid_limit": true},
    "walter": {"name": "Walter", "age": 81, "city": "Mesa AZ 85201", "channel": "voice", "has_primary": false, "has_local_contact": false, "has_fluid_limit": false}
  },
  "forecast": [
    {"day": "Mon", "heat_risk": 1, "high_f": 104, "label": "Minor"},
    {"day": "Thu", "heat_risk": 3, "high_f": 113, "label": "Major"}
  ],
  "medicines": [
    {"photo": "bottle-1", "label_reads": "LASIX 20 MG", "standard_name": "furosemide", "library_id": "CDC-DIU", "tier": "A"},
    {"photo": "bottle-6", "label_reads": "SER\u2026LINE 50 MG", "standard_name": null, "refused": true}
  ],
  "roster": {
    "enrolled": 40,
    "confirmed": 35,
    "no_response": 4,
    "needs_help": 1,
    "confirmed_by": {"self": 26, "family": 7, "local_contact": 2, "pharmacist": 0},
    "rows": [
      {"name": "Rosa", "status": "confirmed", "timeline": ["10:00 text", "10:07 replied 2", "10:09 local contact asked", "10:29 local contact saw her"]},
      {"name": "Walter K.", "status": "no_response", "timeline": ["10:00 call — no answer", "12:00 call — no answer"]},
      {"name": "Gloria T.", "status": "needs_help", "timeline": ["10:12 replied 2", "10:12 auto-reply 211", "10:12 local contact called — no answer", "10:22 called again — no answer"]}
    ]
  },
  "templates": {
    "checkin": "Hi Rosa, it's very hot today. Reply 1 if you're OK, 2 if your AC isn't working, 3 if you need help.",
    "auto_reply_2": "Thanks, Rosa. We're letting Dana know now. For a free ride to a cooling center, call 211."
  },
  "steps": [
    {"step": 1, "time": "Mon 09:00", "description": "Dana confirms permission and starts setup"},
    {"step": 7, "time": "Thu 10:00", "description": "Check-in text to Rosa; first call to Walter, no answer", "engine_rows": [1]},
    {"step": 8, "time": "Thu 10:07", "description": "Rosa replies 2", "engine_rows": [3]}
  ]
}
```

### 2.4 Episode initial state (created by the browser for Rosa's episode at step 7)

```json
{
  "person_id": "rosa",
  "date": "2026-07-10",
  "has_primary": true,
  "has_local_contact": true,
  "channel": "text",
  "state": "SCHEDULED",
  "reason": "",
  "closed_by": null,
  "backup_call_attempts": 0,
  "elder_contacts_today": 0,
  "primary_timer_started_at": null,
  "backup_timer_started_at": null,
  "pending_backup_call": false,
  "ask_button_used": false,
  "local_contact_asked": false,
  "names": {"elder": "Rosa", "primary": "Dana", "contact": "Elena", "pronoun": "she", "possessive": "her"},
  "medicines_on_file": ["furosemide", "lisinopril", "quetiapine", "sertraline"],
  "has_fluid_limit": true,
  "inside_call_window": true,
  "event_ids_seen": [],
  "timeline": []
}
```

---

## 3. Full test list

### 3.1 `tests/test_escalation_route.py`

| Test name | Covers |
|---|---|
| `test_step_route_reply_2_rosa` | POST with Rosa + reply 2 returns state PRIMARY_ALERTED, reason ac, three actions |
| `test_step_route_reply_1_confirmed` | Reply 1 returns CONFIRMED by self |
| `test_step_route_walter_checkin_due` | Walter SCHEDULED + checkin_due → AWAITING_ELDER |
| `test_step_route_duplicate_event` | Same event id twice → unchanged episode, empty actions (row 29 / G9) |
| `test_step_route_bad_state` | Unrecognised state string → HTTP 422 |
| `test_step_route_missing_event_id` | Event without id → HTTP 422 |
| `test_step_route_callback_key_1_confirmed` | BACKUP_CHECKING + callback_key 1 → CONFIRMED by local_contact (row 19) |

### 3.2 `tests/test_scenario_route.py`

| Test name | Covers |
|---|---|
| `test_scenario_people_present` | Response contains rosa and walter people |
| `test_scenario_forecast_seven_days` | Forecast has 7 entries, Mon–Sun |
| `test_scenario_medicines_six` | Response lists 6 medicines; bottle-6 has refused=true, standard_name=null |
| `test_scenario_roster_counts` | enrolled=40, confirmed=35, no_response=4, needs_help=1 |
| `test_scenario_confirmed_by` | confirmed_by: self=26, family=7, local_contact=2 |
| `test_scenario_templates_present` | checkin template text matches §8.5 exactly |
| `test_scenario_thirteen_steps` | steps list has exactly 13 entries |

### 3.3 `tests/test_scenario_steps.py`

**Default path (13 steps in order):**

| Test name | Covers | Spec |
|---|---|---|
| `test_step01_permission_setup` | Setup data present in scenario response | AC1 |
| `test_step02_recognize_five_named_one_refused` | 5 results with standard_name, 1 with standard_name=null and refused=true; none with a completed hidden name | AC2, E8 |
| `test_step03_explain_six_medicines` | Combination rule raises lisinopril to tier A; sertraline is tier B; tier_a_count=3; metformin and atorvastatin checked=true id=NONE | AC4, AC5 |
| `test_step04_opt_in_texts` | Scenario data includes opt-in template text for Rosa and Elena | AC1 |
| `test_step05_level2_alert` | Forecast day Mon=heat_risk 2 is present | AC1 |
| `test_step06_plan_level3` | POST /api/plan with Thursday data returns push_text, 3 actions, tier_a_count=3 | AC3 |
| `test_step07_checkin_rosa_walter` | Rosa episode: SCHEDULED+checkin_due → AWAITING_ELDER, send_checkin. Walter episode: SCHEDULED+checkin_due → AWAITING_ELDER, call_elder | AC1, row 1 |
| `test_step08_rosa_reply_2` | AWAITING_ELDER+elder_reply reply=2 → PRIMARY_ALERTED, reason=ac, actions include auto_reply_211 and urgent_alert_primary | AC6, row 3 |
| `test_step09_dana_tap_ask_elena` | PRIMARY_ALERTED+primary_tap_ask → BACKUP_CALLING, action call_local_contact_ask; then BACKUP_CALLING+local_key key=1 → BACKUP_CHECKING, schedule_callback in 20 min | AC11, rows 12, 15 |
| `test_step10_elena_callback_1` | BACKUP_CHECKING+callback_key key=1 → CONFIRMED, closed_by=local_contact, tell_primary_saw_ok | AC11, row 19 |
| `test_step11_walter_12_00` | Walter AWAITING_ELDER+retry_due (no primary) → AWAITING_ELDER (row 8a); then elder_call_unanswered no primary no local → NEEDS_PERSON (row 10) | rows 8a, 10 |
| `test_step12_pharmacy_counts_default` | Scenario roster: 35/4/1 with self=26, family=7, local_contact=2 | AC8, AC16 |
| `test_step13_heatrisk_below3_expires` | OPEN+heatrisk_below_3 → EXPIRED, expire_episode action | AC1, row 28 |

**P1 branches:**

| Test name | Covers | Spec §11.2 |
|---|---|---|
| `test_branch_rosa_reply_1` | AWAITING_ELDER+reply_1 → CONFIRMED by self | P1 |
| `test_branch_rosa_reply_3` | AWAITING_ELDER+reply_3 → PRIMARY_ALERTED, reason=help, auto_reply_911 | P1 |
| `test_branch_rosa_reply_unclear` | AWAITING_ELDER+unclear_reply → PRIMARY_ALERTED, reason=unclear | P1 |
| `test_branch_rosa_no_reply` | AWAITING_ELDER+retry_due has_primary → PRIMARY_ALERTED, reason=no_reply, urgent_alert (row 8) | P1 |
| `test_branch_dana_tap_reached` | PRIMARY_ALERTED+primary_tap_reached → CONFIRMED by family | P1 |
| `test_branch_walter_answers_1` | AWAITING_ELDER+elder_reply reply=1 walter (no primary) → CONFIRMED by self | P1 |

**Acceptance checks (stateless assertions across the full path):**

| Test name | Covers |
|---|---|
| `test_ac7_urgent_alert_stays_open_until_person` | No engine event (timeout, retry, day-end) produces CONFIRMED without a human action | AC7, AC12 |
| `test_ac13_local_contact_not_called_without_yes` | An episode with has_local_contact=False never gets a call_local_contact action | AC13 |
| `test_ac14_call_window_enforced` | Event outside 08:00–20:00 with row 6 scenario → NEEDS_PERSON not BACKUP_CALLING | AC14 |
| `test_ac15_all_actions_in_timeline` | After a 3-step Rosa trace, every action name appears in episode["timeline"] | AC15 |

---

## 4. Sub-tasks

### Group A — Default path of the 13 steps (build first)

#### A1. `POST /api/escalation/step` endpoint
**Intent:** Expose the existing tested engine over HTTP so the browser can be stateless.
**Outcomes:** `POST /api/escalation/step` with a valid episode+event returns the new episode and actions. Pydantic validates both inputs; a malformed request returns HTTP 422. The function is a one-line wrapper: `episode, actions = step(request_body.episode, request_body.event)`.
**Steps:**
1. Create `api/routes/escalation.py` with a Pydantic `StepRequest(episode: dict, event: dict)` body and a `StepResponse(episode: dict, actions: list)` return.
2. Register the router in `api/main.py`.
3. Write `tests/test_escalation_route.py` (7 tests from §3.1).
4. Run `pytest tests/test_escalation_route.py` — all pass.
**Files:** `api/routes/escalation.py`, `api/main.py`, `tests/test_escalation_route.py`
**Status:** [ ] pending

---

#### A2. `GET /api/scenario` endpoint
**Intent:** Give the browser all fixed scenario data in one call so no data is hard-coded in JS.
**Outcomes:** The endpoint returns the shape from §2.3. Forecast is Mon–Sun (7 days). Medicines include bottle-6 with `refused: true`, `standard_name: null`. Roster shows 35/4/1. Templates include every text from §8.5.
**Steps:**
1. Create `scenario/data.py` with all data as Python dicts. No I/O, no model calls.
2. Create `api/routes/scenario.py` returning `scenario/data.py` as JSON.
3. Register in `api/main.py`.
4. Write `tests/test_scenario_route.py` (7 tests from §3.2).
5. Run `pytest tests/test_scenario_route.py` — all pass.
**Files:** `scenario/data.py`, `api/routes/scenario.py`, `api/main.py`, `tests/test_scenario_route.py`
**Status:** [ ] pending

---

#### A3. Static file serving
**Intent:** FastAPI already mounts `web/` as `StaticFiles` in `api/main.py` when the directory exists. Creating the directory activates it.
**Outcomes:** `GET /` serves `web/index.html`. All JS and CSS load with no build step.
**Steps:**
1. Create `web/index.html` with the structural shell: stage div, five panel slots (caregiver, rosa, elena, walter, controls bar), plus the AI badge and the safety sentence placeholder.
2. Create `web/style.css` with the dark stage, four heat-level accent colors (yellow/orange/red/magenta for levels 1–4), IBM Plex Sans import, three-column layout with media-query breakpoints at 820 px and 390 px.
3. Create stub `web/app.js`, `web/panels/caregiver.js`, `web/panels/rosa.js`, `web/panels/elena.js`, `web/panels/walter.js`, `web/panels/controls.js` (each file exports one `init()` function and one `render(state)` function).
4. Confirm `GET /` returns HTTP 200 with `text/html` and the page loads without console errors.
**Files:** `web/index.html`, `web/style.css`, `web/app.js`, `web/panels/*.js`
**Status:** [ ] pending

---

#### A4. Scenario engine (`app.js`) and step sequencer
**Intent:** `app.js` owns the demo state: current step index, the current episode for Rosa and the current episode for Walter, the AI source badge, and the branch selection. It calls the API and passes results to the panel renderers.
**Outcomes:** On "Next" press, the step function for the current step runs, the panels update, and the step counter advances. Reset returns to step 1 with fresh episodes. The AI badge reads `AI: live` or `AI: sample results` from the most recent `source` field.
**Steps:**
1. On page load, call `GET /api/scenario` once and store the result as `window.SCENARIO`.
2. Define `createRosaEpisode()` and `createWalterEpisode()` from `SCENARIO.people`.
3. Implement `steps[0..12]` as an array of async functions, one per step. Each function:
   - Posts to the relevant API endpoints.
   - Calls `renderAll(state)` after each response.
4. `controls.js` calls `app.advanceStep()` on Next, `app.reset()` on Reset, `app.playAll()` on Play all (1 s between steps, pause button appears), and `app.showBranches()` on Branches.
5. The AI source badge is updated after every `recognize`, `explain`, and `plan` call, using the returned `source` field.
**Files:** `web/app.js`, `web/panels/controls.js`
**Status:** [ ] pending

---

#### A5. Steps 1–6 (setup, medicine reading, explain, plan)
**Intent:** Reproduce the visual flow of steps 1–6: setup confirmation, six bottle photos with one refused, the medicine cards, and today's plan.
**Outcomes:** Step 2 shows 5 named cards and 1 "Name unclear — caregiver must supply" card. Step 3 shows tier chips (A/B/none), CDC links, the combination note on lisinopril, and the fixed safety sentence. Step 6 shows the push text and 3 action bullets. Every medicine-carrying screen carries the fixed safety sentence (FR-A9). Every simulated element (push, photo, text) carries a "Simulated" label.
**Steps:**
1. `caregiver.js renderMedicines(results)` — render one card per medicine. If `checked === false`, render "not checked" text. If `id === "NONE"` and `checked === true`, render "Not listed…" text. Never render a hidden name.
2. `caregiver.js renderPlan(planResponse)` — render push text and 3 action bullets. Add fixed safety sentence below.
3. Step 2 in `app.js` calls `POST /api/recognize` with the 6 simulated bottle images from `SCENARIO.medicines` (send the `label_reads` text as the simulated image data or use the fixed sample; note G-26).
4. Step 3 calls `POST /api/explain` with the confirmed names.
5. Step 6 calls `POST /api/plan` with Thursday forecast data, the 6 medicines (using IDs from step 3), the Rosa situation, and person info.
**Files:** `web/panels/caregiver.js`, `web/app.js`
**Status:** [ ] pending

---

#### A6. Steps 7–11 (check-in and escalation)
**Intent:** Show the full default escalation path: Rosa replies 2, Dana taps "Ask Elena", Elena presses 1 twice, Walter's two unanswered calls.
**Outcomes:** Step 7 shows Rosa receiving the check-in text (Rosa panel) and Walter's call card ringing. Step 8 shows Rosa's reply bubble, the 211 auto-reply, and the urgent alert with three buttons in the caregiver app. Step 9 shows Elena's incoming call card with script captions and keypad; Elena presses 1; the caregiver app shows "Elena is going over. We'll call her back at 10:29." Step 10 shows the callback call card; Elena presses 1; the alert closes as confirmed. Step 11 shows Walter's 12:00 call card; no answer; Walter's episode moves to NEEDS_PERSON.
**Steps:**
1. Each engine step calls `POST /api/escalation/step` with the current episode and the event for that step. The updated episode and actions are stored.
2. `caregiver.js renderAlert(episode, actions)` — when state is PRIMARY_ALERTED, render the alert card with three buttons: "Call Mom", "Ask Elena to check on her", "I reached her".
3. `caregiver.js renderLocalContactStatus(episode, actions)` — render the status lines from §8.5 as they arrive (Calling Elena…, Elena is going over…, ✓ Elena saw Mom…).
4. `elena.js renderCallCard(action, episode)` — incoming call card, script captions from templates, keypad showing only valid keys (1 and 2 for request; 1, 2, 3 for callback).
5. `rosa.js renderMessage(text, incoming)` — render iOS-style bubble, gray for incoming, green for Rosa's reply.
6. `walter.js renderCallCard(answered)` — dark landline card, waveform animation, two outcome buttons (press 1 / no answer).
7. After step 10 completes, the Rosa episode state is CONFIRMED. After step 11, Walter's episode state is NEEDS_PERSON.
**Files:** `web/app.js`, `web/panels/caregiver.js`, `web/panels/elena.js`, `web/panels/rosa.js`, `web/panels/walter.js`
**Status:** [ ] pending

---

#### A7. Steps 12–13 (pharmacy and expiry) and the AI badge
**Intent:** Complete the default path and ensure every screen carries the correct honest labels.
**Outcomes:** Step 12 is a no-interaction step showing the pharmacy count card (35/4/1 with confirmed-by breakdown) in the caregiver app. Step 13 shows Walter's episodes moving to EXPIRED and the plan marked "Expired — forecast updated". The AI badge is always visible and always reads `AI: live` or `AI: sample results`.
**Steps:**
1. Step 12 renders a summary card in the caregiver app using the roster data from `SCENARIO.roster`.
2. Step 13 calls `POST /api/escalation/step` with `heatrisk_below_3` event on Walter's episode; renders the EXPIRED state.
3. The AI badge reads from `window.SCENARIO_STATE.lastSource` updated after every AI call.
4. Every simulated element (push notifications, text messages, calls, photos, the forecast) has a `<span class="simulated-label">Simulated</span>` node. Every medicine-carrying screen has the fixed safety sentence.
5. Run `pytest tests/test_scenario_steps.py` covering steps 1–13 and the acceptance check tests — all pass.
**Files:** `web/panels/caregiver.js`, `web/app.js`, `tests/test_scenario_steps.py`
**Status:** [ ] pending

---

### Group B — P1 branches

#### B1. P1 branch selector in the demo controls
**Intent:** Let the presenter pick a branch before running step 8 (Rosa's reply). After selection the step sequencer sends the correct event to the engine.
**Outcomes:** Pressing "Branches" before step 8 shows a dropdown or modal with the P1 reply options (1, 2 default, 3, unclear, no reply). After step 8 the choice is locked. The caregiver-action branches (Ask Elena / I reached her) appear as actual buttons in the alert card.
**Steps:**
1. `controls.js` renders a branches modal with the §11.2 P1 options.
2. `app.js` stores the selected branch in `window.SCENARIO_STATE.branch`.
3. Steps 7 onward read `branch` to construct the event payload for step 8 and step 9.
4. For the "Dana taps I reached her" branch, the alert card's "I reached her" button fires `primary_tap_reached`.
5. For the "Walter answers and presses 1" branch, `walter.js` shows a press-1 outcome.
**Files:** `web/panels/controls.js`, `web/app.js`
**Status:** [ ] pending

#### B2. P1 branch tests
**Intent:** Confirm every P1 branch returns correct engine output.
**Outcomes:** All 6 P1 branch tests in §3.3 pass.
**Steps:**
1. Add the 6 `test_branch_*` tests to `tests/test_scenario_steps.py`.
2. Run `pytest tests/test_scenario_steps.py -k test_branch` — all pass.
**Files:** `tests/test_scenario_steps.py`
**Status:** [ ] pending

---

### Group C — P2 items (build only if time allows)

#### C1. Responsive layout check at four widths
**Intent:** FR-D4 requires 1920, 1280, 820 and 390 px widths to show controls visible, active panel in view, no horizontal overflow.
**Steps:**
1. Test manually at all four widths in a browser.
2. Adjust `web/style.css` media queries and panel visibility until passing.
**Status:** [ ] pending (P2)

#### C2. P2 branch: 30-minute auto-timeout
**Intent:** Show the automatic Elena call after 30 minutes of no caregiver action (row 13).
**Steps:**
1. Add a branch option in the controls.
2. Fire `primary_timeout` event at step 9 for this branch.
**Status:** [ ] pending (P2)

#### C3. P2 branch: Elena callback — no answer at door / she needs help
**Intent:** Show the door_no_answer (row 21) and backup_says_help (row 20) branches.
**Status:** [ ] pending (P2)

---

## 5. Test commands

```bash
# Run only new M3 tests
pytest tests/test_escalation_route.py tests/test_scenario_route.py tests/test_scenario_steps.py -v

# Run full suite (must stay green)
pytest

# Run a single test
pytest tests/test_scenario_steps.py::test_step08_rosa_reply_2 -v
```

---

## 6. Decisions inherited from the build brief (§4)

- No bundler, no npm install. All JS is plain ES modules loaded with `type="module"` in `index.html`.
- The browser is the stateholder; the server is stateless. The browser sends the full episode to `POST /api/escalation/step` and stores the returned episode.
- Simulated images for `recognize` at step 2: the browser sends one `multipart/form-data` request per bottle using the sample PNG files in `scenario/images/` (created by the scenario module; see G-26).
- The fixed safety sentence text is: "HeatCare doesn't give dosing or medical advice. Ask a pharmacist or doctor before changing anything."

---

## 7. Open items (see `docs/GUESSES.md`)

- **G-26:** What image files does the browser send to `POST /api/recognize` for the simulated bottles at step 2?
- **G-27:** Which step renders the heat-gradient header color change in the caregiver app: when does the stage color update?
- **G-28:** Does the pharmacy counts card in step 12 appear in the caregiver app panel, as a separate panel, or as the pharmacy view panel?

---

## 5. Result of the build (Dec 2) — built by Claude in the claude.ai project, not by Bob

**Tests: 665 pass, 0 fail** (51 new in `tests/test_scenario_steps.py`). The file holds Bob's three planned test files in one: the scenario endpoint, the step route, the 13 steps, the six P1 branches, the counts-by-branch table (9 branches) and four acceptance checks.

**Built:** `scenario/data.py`, `api/routes/escalation.py`, `api/routes/scenario.py` (with `/api/pharmacy/roster`), `web/index.html`, `web/style.css`, `web/app.js`, `web/panels.js`; pronoun fix in `escalation/templates.py`.

**Checked in a browser (headless Chrome, sample provider):** the 13 steps run in order from a clean reset with no console error; no horizontal overflow at 1920, 1280, 820 and 390 px; the branches "Rosa replies 1", "Walter presses 1", "I reached her" and "no reply" end in the states and counts the spec gives. **Checked live (cloud model API), through the same three API calls the page makes:** five bottles named, the hidden one refused; six matches as expected; a plan that passed every check.

**Group A (default path): done. Group B (P1 branches): done**, chosen in the Branches dialog or by tapping the buttons on the urgent alert. **Group C (P2): not built** (30-minute auto-call, Elena's other answers, log outcome). The engine covers them in tests.

**Not finished / known limits:**
- Not looked at by a person yet. The user should run it once and say what to change before the video.
- The page was not driven in a browser with the live provider; the live calls were made through the API in the same order.
- P2 branch "Elena presses 3" would speak the wrong closing line (the engine pairs it with the callback-2 text). Not reachable from the page.
- Play all waits a fixed 2.6 seconds between steps; a live step 2 takes about 6 seconds and simply finishes before the next one starts.

