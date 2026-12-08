# PLAN-M0 — Rules, library, alert thresholds and the escalation engine

Milestone: M0  
Mode at build time: Agent  
Spec refs: `docs/spec/01-escalation.md`, `docs/spec/02-ai-layer.md`, `docs/spec/04-architecture.md`, `docs/spec/05-acceptance.md`  
Build brief ref: `docs/HeatCare-Bob-Build-Brief-v2-20261125.md` §4–5  
Guesses: `docs/GUESSES.md` (all eight decided on 2026-11-29)  
Revision: v2, 2026-11-29. Person review applied: answers to G-01 to G-08 and corrections B1 to B9. Bob wrote v1 in Plan mode; the review edits were made by Claude, not Bob.  
No model is called in M0. No web framework is needed yet.

---

## Overview

M0 lays the deterministic foundation that every later milestone depends on. It produces:

- The repository skeleton from the architecture spec.
- `library/guidance.json` — nine guidance library entries.
- `rules/` — the safety check (banned phrases, fluid-limit phrases, 220-char limit), the combination rule, and the alert thresholds.
- `escalation/` — `step(episode, event) → (episode, actions)` as a pure Python function. The 35-row state table is data, not nested `if` statements. The module also holds constants, fixed message templates, and the privacy check for messages to a local contact.
- `tests/` — one test per state-table row, one per guardrail G1–G9, the full privacy test suite (E10), every banned phrase, the combination rule, every threshold row, and six scenario traces.

The milestone is done when `pytest` is green on all of the above, and no model has been called.

---

## Files to create or change

| File | Purpose |
|---|---|
| `library/__init__.py` | Makes `library` a Python package |
| `library/guidance.json` | The nine guidance library entries (§9.3) |
| `rules/__init__.py` | Makes `rules` a Python package |
| `rules/safety.py` | Safety check on generated text: 220-char limit, always-banned phrases, fluid-limit phrases |
| `rules/combination.py` | Combination rule: diuretic present → raise any ACE inhibitor or ARB to tier A, tag CDC-COMBO |
| `rules/thresholds.py` | Alert threshold logic (§10.1): given HeatRisk + medicine tiers + conditions → alert level |
| `escalation/__init__.py` | Makes `escalation` a Python package |
| `escalation/constants.py` | All named constants from §8.2 (`CHECKIN_TIME`, `RETRY_TIME`, etc.) and state/reason/action enums |
| `escalation/templates.py` | All fixed message templates from §8.5 as named string constants; template-rendering helper |
| `escalation/privacy.py` | Privacy check (§8.6): masks names, tests rendered messages against banned words and medicine/class lists |
| `escalation/engine.py` | `step(episode, event) → (episode, actions)`; state table as a list of row dicts; no I/O |
| `tests/__init__.py` | Makes `tests` a Python package |
| `tests/test_state_table.py` | 35 parametrized test cases, one per state-table row |
| `tests/test_guardrails.py` | 9 test cases, one per guardrail G1–G9 |
| `tests/test_privacy.py` | Privacy tests: all templates × all reasons × scenario people; awkward names; leaking sentences |
| `tests/test_safety.py` | One test per banned phrase (12 always-banned + 6 fluid-limit); length limit; empty string |
| `tests/test_combination.py` | Combination rule: diuretic + ACE, diuretic + ARB, diuretic alone, ACE alone, ARB alone |
| `tests/test_thresholds.py` | One test per threshold row in §10.1 |
| `tests/test_scenarios.py` | Six scenario traces as integration tests |
| `docs/GUESSES.md` | Already created; updated throughout the build |
| `conftest.py` (repo root) | pytest configuration; shared fixtures for episode and event factories |

No other files are created or changed in M0.

---

## Data shapes

### Episode

```python
{
    "person_id": "rosa",
    "date": "2026-07-09",
    "has_primary": True,
    "has_local_contact": True,          # opted in
    "channel": "text",                  # "text" | "voice"
    "state": "AWAITING_ELDER",
    "reason": "ac",                     # "" | "ac" | "help" | "unclear" | "no_reply"
                                        #   | "backup_says_help" | "door_no_answer"
                                        #   | "backup_no_report"
    "closed_by": None,                  # None | "self" | "family" | "local_contact"
                                        #      | "pharmacist"
    "backup_call_attempts": 0,          # counts calls to local contact; cap 4
    "elder_contacts_today": 1,          # counts scheduled contacts; cap 2
    "primary_timer_started_at": None,   # ISO timestamp or None
    "backup_timer_started_at": None,    # ISO timestamp or None
    "pending_backup_call": False,       # True while a request call is in flight
    "ask_button_used": False,           # True once the caregiver taps "Ask Elena"
    "local_contact_asked": False,       # True once ANY request call to the local contact
                                        #   was placed (tap or automatic); at most once per episode
    "names": {                          # used to render templates; never hard-coded
        "elder": "Rosa", "primary": "Dana", "contact": "Elena",
        "pronoun": "she", "possessive": "her"
    },                                  # "primary" is None when there is no family on file
    "event_ids_seen": [],               # for idempotency (G9)
    "timeline": [                       # append-only; every event and action logged
        {"time": "2026-07-09T10:00:00", "type": "event", "name": "checkin_due"},
        {"time": "2026-07-09T10:00:00", "type": "action", "name": "send_checkin"}
    ]
}
```

### Event

Event names are generic and never encode conditions. Whether a primary or a local
contact exists is always read from the episode. The event names are:
`checkin_due`, `elder_reply` (payload `reply`), `retry_due`, `elder_call_unanswered`,
`primary_tap_reached`, `primary_tap_ask`, `primary_timeout`, `local_key` (payload `key`),
`local_no_pickup`, `callback_key` (payload `key`), `callback_no_pickup`,
`pharmacist_log` (payload `outcome`), `window_closes`, `day_ends`, `heatrisk_below_3`.

```python
{
    "id": "evt-001",            # unique per event; used for idempotency
    "name": "checkin_due",      # see constants.py
    "time": "2026-07-09T10:00:00",
    "payload": {}               # event-specific data, e.g. {"reply": "1"} or {"key": "2"}
}
```

### Action

```python
{
    "name": "send_checkin",           # see constants.py
    "recipient": "elder",             # "elder" | "primary" | "local_contact"
    "template_key": "checkin",        # key into templates.py
    "params": {"who": "Dana", ...},   # template fill values; {} for parameterless templates
    "schedule_in_minutes": None       # None = now; integer = schedule after N minutes
}
```

### Guidance library entry (library/guidance.json)

```json
{
  "id": "CDC-DIU",
  "class": "Diuretic",
  "tier": "A",
  "effect": "Can reduce thirst and cause fluid loss, dehydration and electrolyte imbalance, with a risk of fainting and falls",
  "cdc_url": "https://www.cdc.gov/heat-health/hcp/clinical-guidance/heat-and-medications-guidance-for-clinicians.html"
}
```

---

## State table data format (escalation/engine.py)

Each row of the state table is one dict in a `ROWS` list. The engine iterates the list and applies the first row whose `state`, `event`, and optional `condition` function all match.

```python
{
    "row": 3,
    "state": "AWAITING_ELDER",
    "event": "elder_reply",
    "condition": lambda ep, ev: ev["payload"]["reply"] == "2" and ep["has_primary"],
    "actions": ["auto_reply_211", "urgent_alert_primary", "start_primary_timer"],
    "next_state": "PRIMARY_ALERTED",
    "set_reason": "ac"
}
```

Rows where the state is "any open state" use a sentinel `state` value of `"OPEN"` and the engine expands this to the five open states.

---

## Full test list

### test_state_table.py — 35 tests, one per row

| Test name | Row | Spec reference |
|---|---|---|
| `test_row_01_checkin_due_opted_in` | 1 | §8.3 row 1 |
| `test_row_02_reply_1_confirmed_by_self` | 2 | §8.3 row 2 |
| `test_row_03_reply_2_has_primary` | 3 | §8.3 row 3 |
| `test_row_04_reply_3_has_primary` | 4 | §8.3 row 4 |
| `test_row_05_unclear_reply_has_primary` | 5 | §8.3 row 5 |
| `test_row_06_reply_2_no_primary_local_opted_in` | 6 | §8.3 row 6 |
| `test_row_07_reply_2_no_primary_no_local` | 7 | §8.3 row 7 |
| `test_row_08_no_reply_12_has_primary` | 8 | §8.3 row 8 |
| `test_row_08a_no_reply_12_no_primary` | 8a | §8.3 row 8a |
| `test_row_09_12_call_unanswered_no_primary_local_opted_in` | 9 | §8.3 row 9 |
| `test_row_10_12_call_unanswered_no_primary_no_local` | 10 | §8.3 row 10 |
| `test_row_11_primary_taps_reached` | 11 | §8.3 row 11 |
| `test_row_12_primary_taps_ask_local` | 12 | §8.3 row 12 |
| `test_row_13_primary_timeout_local_opted_in` | 13 | §8.3 row 13 |
| `test_row_14_primary_timeout_no_local` | 14 | §8.3 row 14 |
| `test_row_15_local_presses_1` | 15 | §8.3 row 15 |
| `test_row_16_local_presses_2` | 16 | §8.3 row 16 |
| `test_row_17_no_pickup_first_attempt` | 17 | §8.3 row 17 |
| `test_row_18_no_pickup_second_attempt` | 18 | §8.3 row 18 |
| `test_row_19_callback_presses_1_ok` | 19 | §8.3 row 19 |
| `test_row_20_callback_presses_2_needs_help` | 20 | §8.3 row 20 |
| `test_row_21_callback_presses_3_no_answer` | 21 | §8.3 row 21 |
| `test_row_21a_callback_not_picked_up_first` | 21a | §8.3 row 21a |
| `test_row_22_callback_other_or_second_no_pickup` | 22 | §8.3 row 22 |
| `test_row_23_elder_replies_1_open_state_clear_reason` | 23 | §8.3 row 23 — reason `no_reply`/`unclear` → CONFIRMED |
| `test_row_23a_elder_replies_1_open_state_serious_reason` | 23a | §8.3 row 23a — reason `ac`/`help`/backup → state unchanged (G-02 in GUESSES.md) |
| `test_row_24_primary_taps_reached_any_open` | 24 | §8.3 row 24 |
| `test_row_25_pharmacist_logs_ok` | 25 | §8.3 row 25 |
| `test_row_26_pharmacist_logs_other` | 26 | §8.3 row 26 |
| `test_row_27_call_window_closes_non_backup_state` | 27 | §8.3 row 27 |
| `test_row_27a_call_window_closes_backup_state` | 27a | §8.3 row 27a |
| `test_row_28_day_ends_or_heatrisk_drops` | 28 | §8.3 row 28 |
| `test_row_29_duplicate_event_no_change` | 29 | §8.3 row 29 |
| `test_row_30_elder_replies_urgent_in_open_state` | 30 | §8.3 row 30 |
| `test_row_31_elder_replies_urgent_after_confirmed` | 31 | §8.3 row 31 |

Each test asserts:
- The returned `episode["state"]` matches the "Next state" column.
- The returned `episode["reason"]` matches the "Reason" column when a reason is set.
- The returned `actions` list contains exactly the named actions (by `name` field), no more, no less.
- `episode["closed_by"]` is set when the row closes the episode.
- The event appears in `episode["timeline"]`.

### test_guardrails.py — 9 tests

| Test name | Guardrail | What it asserts |
|---|---|---|
| `test_g1_unknown_reply_never_confirmed` | G1 | A reply the table does not name never produces a CONFIRMED state |
| `test_g2_timeout_cannot_confirm` | G2 | A timer event in AWAITING_ELDER never produces CONFIRMED |
| `test_g3_no_checkin_outside_call_window` | G3 | `checkin_due` event at 07:59 produces no actions and no state change |
| `test_g3_retry_in_window_completes_after_window` | G3 | A callback promise made at 19:56 fires at 20:16 (after 20:00); the engine accepts the callback event |
| `test_g4_daily_cap_elder` | G4 | A third `checkin_due` event in the same episode is blocked |
| `test_g4_daily_cap_backup` | G4 | A fifth call to the local contact is blocked |
| `test_g5_no_emergency_services` | G5 | No action in any row has `name` or `template_key` containing "911" as a contact; the 911 reference is only in a message to the elder |
| `test_g6_no_911_message_without_reply` | G6 | Row 8 (no reply) produces no auto-reply containing "911" text |
| `test_g7_local_contact_not_called_without_optin` | G7 | A local contact who has not opted in is never the recipient of a call action |
| `test_g8_messages_to_local_pass_privacy_check` | G8 | All rendered templates destined for a local contact are run through the privacy check; none are rejected |
| `test_g9_duplicate_event_idempotent` | G9 | Sending the same event twice returns `actions == []` on the second call |

Note: G3 produces two tests (one for block, one for in-flight continuation). Total tests in this file: 10, covering all 9 guardrail IDs.

### test_privacy.py — E10 coverage

| Test name | What it covers |
|---|---|
| `test_all_templates_pass_for_rosa` | Every §8.5 local-contact template rendered for Rosa (every reason, every arm) passes §8.6 |
| `test_all_templates_pass_for_walter` | Same for Walter (no family → "Walter listed you as his nearby contact") |
| `test_name_masking_suppresses_match` | A contact named "Lisinopril" does not trigger a medicine-name rejection |
| `test_awkward_name_no_rejection` | A contact whose first name equals a medicine brand does not trip the check on templates |
| `test_leaking_sentence_caught_pill` | A manually crafted sentence containing "pill" is caught |
| `test_leaking_sentence_caught_meds` | A sentence containing "meds" (whole word) is caught |
| `test_leaking_sentence_caught_medicine_name` | A sentence containing the person's on-file medicine name is caught |
| `test_leaking_sentence_caught_class_name` | A sentence containing a library class name ("diuretic") is caught |
| `test_air_conditioning_not_caught` | The phrase "air conditioning" does not match the `condition` whole-word ban (G-05 in GUESSES.md) |
| `test_conditioning_not_caught` | The word "conditioning" alone does not match |
| `test_condition_whole_word_caught` | The word "condition" as a whole word is caught |
| `test_all_reason_variants_pass` | Templates rendered for all five `{reason}` values pass the privacy check |
| `test_no_family_variant_passes` | The "Walter listed you as his nearby contact" `{who}` variant passes |

### test_safety.py — safety check on generated text

| Test name | Phrase / check |
|---|---|
| `test_ban_stop_taking` | `stop taking` |
| `test_ban_skip_whole_word` | `skip` as whole word |
| `test_ban_skip_not_triggered_in_skippy` | `skippy` does not match (whole-word check) |
| `test_ban_take_less` | `take less` |
| `test_ban_lower_the_dose` | `lower the dose` |
| `test_ban_switch_to` | `switch to` |
| `test_ban_double_whole_word` | `double` as whole word |
| `test_ban_half_dose` | `half dose` |
| `test_ban_half_a_dose` | `half a dose` |
| `test_ban_half_tablet` | `half tablet` |
| `test_ban_half_a_tablet` | `half a tablet` |
| `test_ban_half_pill` | `half pill` |
| `test_ban_half_a_pill` | `half a pill` |
| `test_fluid_ban_drink_more` | `drink more` (fluid limit) |
| `test_fluid_ban_extra_water` | `extra water` (fluid limit) |
| `test_fluid_ban_stay_hydrated` | `stay hydrated` (fluid limit) |
| `test_fluid_ban_plenty_of_water` | `plenty of water` (fluid limit) |
| `test_fluid_ban_plenty_of_fluids` | `plenty of fluids` (fluid limit) |
| `test_fluid_ban_more_fluids` | `more fluids` (fluid limit) |
| `test_fluid_phrases_allowed_without_limit` | Fluid phrases pass when no fluid limit is set |
| `test_220_char_limit` | A 220-character string is rejected |
| `test_219_char_allowed` | A 219-character string is accepted |
| `test_empty_string_rejected` | Empty string is rejected |
| `test_case_insensitive` | `STOP TAKING` (uppercase) is rejected |

### test_combination.py — combination rule

| Test name | Scenario |
|---|---|
| `test_diuretic_and_ace_raises_to_A` | furosemide (DIU) + lisinopril (ACE) → lisinopril raised to tier A, tagged CDC-COMBO |
| `test_diuretic_and_arb_raises_to_A` | furosemide (DIU) + losartan (ARB) → losartan raised to tier A, tagged CDC-COMBO |
| `test_diuretic_alone_stays_A` | furosemide alone → tier A, no CDC-COMBO tag |
| `test_ace_alone_stays_B` | lisinopril alone → tier B, no change |
| `test_arb_alone_stays_B` | losartan alone → tier B, no change |
| `test_no_combination_no_change` | quetiapine + metformin → neither raised |

### test_thresholds.py — alert threshold rows (§10.1)

| Test name | HeatRisk | Conditions | Expected alert level |
|---|---|---|---|
| `test_heatrisk_3_always_alerts` | 3 | — | alert |
| `test_heatrisk_4_always_alerts` | 4 | — | alert |
| `test_heatrisk_2_tier_a_medicine_alerts` | 2 | tier A medicine | alert |
| `test_heatrisk_2_no_ac_alerts` | 2 | no working AC | alert |
| `test_heatrisk_2_lives_alone_alerts` | 2 | lives alone | alert |
| `test_heatrisk_2_no_conditions_app_only` | 2 | none of above | app_only |
| `test_heatrisk_1_no_alert` | 1 | — | none |
| `test_heatrisk_0_no_alert` | 0 | — | none |
| `test_checkin_runs_at_heatrisk_3` | 3 | — | check-in sent |
| `test_checkin_runs_at_heatrisk_4` | 4 | — | check-in sent |
| `test_checkin_not_sent_at_heatrisk_2` | 2 | — | no check-in |

### test_scenarios.py — six scenario traces

Each trace creates an episode, feeds a sequence of events to `step()`, and asserts the final state and key actions at each step.

| Test name | Trace | Rows exercised |
|---|---|---|
| `test_scenario_rosa_default_path` | Rosa replies 2 → Dana asks Elena → Elena presses 1 → callback Elena presses 1 → CONFIRMED by local contact | 1, 3, 12, 15, 19 |
| `test_scenario_rosa_no_reply_dana_no_action` | Rosa never replies → 12:00 alert → 30-min timer → Elena called automatically → BACKUP_CALLING | 1, 8, 13 |
| `test_scenario_walter_never_answers` | Walter: 10:00 call no answer → 12:00 call no answer → call unanswered, no primary, no local → NEEDS_PERSON | 1, 8a, 10 |
| `test_scenario_gloria_t` | Gloria replies 2 (no primary, local opted in) → local no pickup twice → NEEDS_PERSON | 6, 17, 18 |
| `test_scenario_rosa_replies_1_before_callback` | Rosa replies 2 → Dana asks Elena → Elena presses 1 → Rosa replies 1 (reason ac) → row 23a, state unchanged, Elena's callback still scheduled (not cancelled) → callback, Elena presses 1 → CONFIRMED by local contact | 3, 12, 15, 23a, 19 — see G-02 |
| `test_scenario_request_at_1955` | Rosa replies 2 at 19:50 → Dana taps Ask at 19:55 → Elena presses 1 at 19:56 → 20:00 window closes (row 27a, unchanged) → callback at 20:16, Elena presses 1 → CONFIRMED by local contact → the old 30-minute `primary_timeout` event (started at 19:50) arrives at 20:20 and matches no row (no action, no state change) | 3, 12, 15, 27a, 19 — see G-04 |

---

## Spec ambiguities and open questions

All eight ambiguities found during planning are recorded in `docs/GUESSES.md`:

| ID | Short description |
|---|---|
| G-01 | State table has 35 rows, not 31 as AGENTS.md states |
| G-02 | "Rosa replies 1 before callback" trace exercises row 23a, not row 23 |
| G-03 | Guardrail block with no primary → no "tell primary" action, empty actions list |
| G-04 | "Request at 19:55" trace sequence and 20:00 window close handling |
| G-05 | "air conditioning" exception implemented via whole-word boundary matching |
| G-06 | Privacy check bans exact class name strings from guidance.json |
| G-07 | Walter trace uses one episode, three sequential step() calls |
| G-08 | "Rosa never replies and Dana does nothing" trace stops at BACKUP_CALLING at 12:30 |

**Person must approve or correct these before the build step starts.**

---

## Additional tests from the person review (2026-11-29)

These are added to the files named. They come from the review decisions B4 to B7.

| Test name | File | What it asserts |
|---|---|---|
| `test_row_23_sends_closing_text_when_contact_asked` | test_state_table.py | Row 23 with `local_contact_asked=True` returns the closing-text action to the local contact |
| `test_row_23_no_closing_text_when_not_asked` | test_state_table.py | Row 23 with `local_contact_asked=False` returns no action to the local contact |
| `test_row_24_sends_closing_text_when_contact_asked` | test_state_table.py | Same for row 24 |
| `test_row_24_no_closing_text_when_not_asked` | test_state_table.py | Same for row 24 |
| `test_row_25_sends_closing_text_when_contact_asked` | test_state_table.py | Same for row 25 |
| `test_row_25_no_closing_text_when_not_asked` | test_state_table.py | Same for row 25 |
| `test_row_06_blocked_by_guardrail` | test_guardrails.py | Row 6 when the call to the local contact is blocked (outside window or cap): no call, NEEDS_PERSON, no "tell primary" (no primary) |
| `test_row_09_blocked_by_guardrail` | test_guardrails.py | Same for row 9 |
| `test_row_13_blocked_by_guardrail` | test_guardrails.py | Row 13 blocked: no call, NEEDS_PERSON, primary is told |
| `test_ask_refused_contact_not_opted_in` | test_guardrails.py | `primary_tap_ask` with no opted-in contact: no row matches, no action, event still in timeline |
| `test_ask_refused_outside_window` | test_guardrails.py | Same, at 20:05 |
| `test_ask_refused_daily_cap` | test_guardrails.py | Same, with the local contact's daily cap reached |
| `test_ask_refused_already_asked` | test_guardrails.py | Same, with `local_contact_asked=True` |
| `test_no_match_logged_in_timeline` | test_guardrails.py | An event with no matching row is appended to the timeline with "no matching row" |
| `test_templates_render_for_walter_without_primary` | test_privacy.py | The no-primary variants contain no primary name and no "let ... know" phrase |
| `test_templates_have_no_hard_coded_names` | test_privacy.py | No stored template contains the strings Rosa, Dana, Elena or Walter |
| `test_guidance_urls_are_the_cdc_page` | test_safety.py | Every entry in guidance.json has the one correct CDC URL |

### Updated test counts

| File | Tests |
|---|---|
| test_state_table.py | 35 rows + 6 closing-text tests = 41 |
| test_guardrails.py | 11 + 9 = 20 |
| test_privacy.py | 13 + 2 = 15 |
| test_safety.py | 24 + 1 = 25 |
| test_combination.py | 6 |
| test_thresholds.py | 11 |
| test_scenarios.py | 6 |
| **Total** | **124** |

---

## Commands to run the tests

```bash
# Run all M0 tests
pytest tests/

# Run a specific file
pytest tests/test_state_table.py
pytest tests/test_guardrails.py
pytest tests/test_privacy.py
pytest tests/test_safety.py
pytest tests/test_combination.py
pytest tests/test_thresholds.py
pytest tests/test_scenarios.py

# Run a single test by name
pytest -k "test_row_08a_no_reply_12_no_primary"
pytest -k "test_scenario_gloria_t"

# Run with verbose output (useful for seeing all 35 state-table row results)
pytest tests/test_state_table.py -v
```

---

## Sub-tasks

### Sub-task 1 — Repository skeleton
**Status:** [ ] pending  
**Intent:** Create all empty package directories and `__init__.py` files so the import paths work before any logic is written.  
**Expected outcomes:** `library/`, `rules/`, `escalation/`, `tests/` all exist as Python packages; `conftest.py` exists at the repo root; `pytest` can be invoked without import errors.  
**Steps:**
1. Create `library/__init__.py` (empty).
2. Create `rules/__init__.py` (empty).
3. Create `escalation/__init__.py` (empty).
4. Create `tests/__init__.py` (empty).
5. Create `conftest.py` with shared fixtures: `make_episode(person_id, has_primary, has_local_contact, state, ...)` and `make_event(name, payload, event_id, time)`.
6. Run `pytest --collect-only` to confirm zero import errors.

---

### Sub-task 2 — Guidance library
**Status:** [ ] pending  
**Intent:** Write `library/guidance.json` with the nine entries from §9.3 so later tests and the combination rule can load it.  
**Expected outcomes:** `library/guidance.json` is valid JSON; it has exactly nine entries; each entry has `id`, `class`, `tier`, `effect`, and `cdc_url`; `python -c "import json; d=json.load(open('library/guidance.json')); assert len(d)==9"` passes.  
**Steps:**
1. Write `library/guidance.json` with entries CDC-DIU, CDC-ACE, CDC-ARB, CDC-COMBO, CDC-APS, CDC-SSRI, CDC-ACH, CDC-LI, CDC-BB.
2. Verify tier values: A for DIU, COMBO, APS, ACH, LI; B for ACE, ARB, SSRI, BB.

---

### Sub-task 3 — Rules module
**Status:** [ ] pending  
**Intent:** Implement `rules/safety.py`, `rules/combination.py`, and `rules/thresholds.py` so the safety tests, combination tests, and threshold tests can run.  
**Expected outcomes:** `pytest tests/test_safety.py tests/test_combination.py tests/test_thresholds.py` all green.  
**Steps:**
1. Write `rules/safety.py`:
   - `is_safe(text: str, has_fluid_limit: bool = False) -> bool`
   - Rejects empty string; rejects string ≥ 220 chars; rejects any always-banned phrase (case-insensitive); rejects any fluid-limit phrase when `has_fluid_limit=True`.
   - Use whole-word matching for `skip` and `double`.
2. Write `rules/combination.py`:
   - `apply_combination_rule(medicines: list[dict]) -> list[dict]`
   - Each medicine dict has at least `{"standard_name": str, "library_id": str, "tier": str}`.
   - If any medicine has `library_id == "CDC-DIU"`, find all medicines with `library_id` in `{"CDC-ACE", "CDC-ARB"}` and set their `tier = "A"` and add `"tag": "CDC-COMBO"`.
   - Returns the updated list; does not mutate input.
3. Write `rules/thresholds.py`:
   - `alert_level(heatrisk: int, tier_a_present: bool, working_ac: bool, lives_alone: bool) -> str`
   - Returns `"alert"`, `"app_only"`, or `"none"`.
   - `checkin_required(heatrisk: int) -> bool` returns True when heatrisk ≥ 3.
4. Write `tests/test_safety.py`, `tests/test_combination.py`, `tests/test_thresholds.py` and run them.

---

### Sub-task 4 — Escalation constants and templates
**Status:** [ ] pending  
**Intent:** Define all named constants and fixed message templates so the engine and privacy tests can reference them without magic strings.  
**Expected outcomes:** Every constant from §8.2 and every template string from §8.5 is importable from `escalation.constants` and `escalation.templates`; no template string is generated or paraphrased.  
**Steps:**
1. Write `escalation/constants.py`:
   - `CHECKIN_TIME`, `RETRY_TIME` as `datetime.time` objects.
   - `PRIMARY_TIMEOUT`, `BACKUP_RETRY`, `BACKUP_CALLBACK` as `datetime.timedelta`.
   - `CALL_WINDOW_START`, `CALL_WINDOW_END` as `datetime.time`.
   - `ELDER_DAILY_CONTACTS = 2`, `BACKUP_DAILY_CALLS = 4`.
   - `State` as a `str` enum: SCHEDULED, AWAITING_ELDER, PRIMARY_ALERTED, BACKUP_CALLING, BACKUP_CHECKING, NEEDS_PERSON, CONFIRMED, EXPIRED.
   - `Reason` as a `str` enum: AC, HELP, UNCLEAR, NO_REPLY, BACKUP_SAYS_HELP, DOOR_NO_ANSWER, BACKUP_NO_REPORT (empty string for none).
   - `OPEN_STATES` as the frozenset of five open-state values.
2. Write `escalation/templates.py`:
   - One named constant per template string in §8.5.
   - Templates never hard-code Rosa, Dana, Elena or Walter. They are stored with placeholders `{elder}`, `{primary}`, `{contact}`, `{pronoun}`, `{possessive}`, `{time}` and rendered from `episode["names"]`.
   - The "no primary contact" variants (the phrases about letting the primary know are left out) are stored as separate strings, not produced by cutting text at run time.
   - `render(template_key, episode, **extra) -> str` fills the placeholders; `render_local_request(who_key, reason_key, episode) -> str` fills `{who}` and `{reason}`; both raise `ValueError` for unknown keys.
   - Wording is copied verbatim from the spec apart from the placeholders; no paraphrasing.
   - The closing text to the local contact ("Thank you, {contact}. {elder} has checked in and is OK. We won't call you back.") is one of the stored templates.

---

### Sub-task 5 — Privacy check
**Status:** [ ] pending  
**Intent:** Implement `escalation/privacy.py` so the privacy test suite (E10) can run.  
**Expected outcomes:** `pytest tests/test_privacy.py` is green; every real template passes; every leaking sentence is caught; no name causes a false rejection.  
**Steps:**
1. Write `escalation/privacy.py`:
   - `privacy_check(text: str, person_first: str, contact_first: str, medicines_on_file: list[str], class_names: list[str]) -> bool`
   - Masks `person_first` and `contact_first` before testing (replace with a placeholder, case-insensitively).
   - Tests the masked text for the banned word-starts, the banned whole words, any medicine name, and any class term from the guidance library.
   - Class terms are loaded from `library/guidance.json` in the code (split into terms such as `diuretic`, `ACE inhibitor`, `ARB`, `antipsychotic`, `SSRI`, `anticholinergic`, `antihistamine`, `lithium`, `beta blocker`) and matched as whole words, so `ARB` never matches inside another word.
   - Returns `True` (passes) or `False` (rejected).
2. Write `tests/test_privacy.py` covering all E10 scenarios (see test list above).
3. Load class names from `library/guidance.json` inside the test; do not hard-code them.

---

### Sub-task 6 — Escalation engine
**Status:** [ ] pending  
**Intent:** Implement `escalation/engine.py` with `step(episode, event) → (episode, actions)` driven by the 35-row state table as data.  
**Expected outcomes:** `pytest tests/test_state_table.py tests/test_guardrails.py` are green.  
**Steps:**
1. Write `escalation/engine.py`:
   - `ROWS`: a list of 35 row dicts (see data shape above).
   - Rows with `state == "OPEN"` are expanded to all five open states during engine initialisation.
   - `step(episode: dict, event: dict) -> tuple[dict, list[dict]]`:
     a. If `event["id"]` is in `episode["event_ids_seen"]`, return `(episode, [])` immediately (G9 / row 29).
     b. Find the first row where `state` matches and `condition(episode, event)` is True (or no condition).
     c. If no row matches, append the event to `timeline` with the note "no matching row", and return `(episode, [])` (G1: unknown input, no action, no state change; acceptance check 15 still sees the event).
     d. Build the actions list; apply `set_reason` if present; apply `next_state`; append to `timeline`; append `event["id"]` to `event_ids_seen`.
     e. Return `(new_episode, actions)`.
   - The function never reads from or writes to files, databases, timers, or queues.
2. For guardrail G3 (call window): add a `time_check` field to relevant rows; the condition function tests `event["time"]` against `CALL_WINDOW_START` / `CALL_WINDOW_END`.
3. For guardrail G4 (daily cap): the condition function checks `episode["elder_contacts_today"]` and `episode["backup_call_attempts"]`.
4. Write `tests/test_state_table.py` and `tests/test_guardrails.py` and run them.

---

### Sub-task 7 — Scenario traces
**Status:** [ ] pending  
**Intent:** Write the six integration tests in `tests/test_scenarios.py` that chain multiple `step()` calls and assert the full sequence of states and actions.  
**Expected outcomes:** `pytest tests/test_scenarios.py` is green; each trace matches the expected state progression and action names exactly.  
**Steps:**
1. Implement the six traces (see test list above).
2. For each trace, assert the state after every `step()` call, not just the last one.
3. For the "request at 19:55" trace, verify that the callback event at 20:16 is accepted and produces actions (G3 exception for in-flight calls).
4. For the "Rosa replies 1 before callback" trace, assert state is UNCHANGED after row 23a, the reason is still `ac`, and the callback to Elena is still pending (G-02).
5. Run `pytest tests/test_scenarios.py -v` and confirm all six pass.

---

### Sub-task 8 — Full green run and GUESSES.md update
**Status:** [ ] pending  
**Intent:** Run the complete test suite, confirm it is green, and update GUESSES.md if any assumption proved wrong during implementation.  
**Expected outcomes:** `pytest tests/` exits with 0 failures; `docs/GUESSES.md` reflects the final state of every assumption.  
**Steps:**
1. Run `pytest tests/ -v`.
2. If any test fails, fix it before proceeding.
3. Review every entry in `docs/GUESSES.md`; update or close each one.
4. Commit: `git add -A && git commit -m "M0: rules, library, thresholds and escalation engine"`.
