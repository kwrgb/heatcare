# PLAN-M2 — Matching and today's plan

**Milestone:** M2 · **Spec:** `docs/spec/02-ai-layer.md` §9.2–9.4, §9.3; `docs/spec/03-demo-scenario.md` §11.3; `docs/spec/05-acceptance.md` §15.1 E2, E5; §15.2 AC3, AC4, AC5, AC9.

**Done when:** `pytest` is green; the six scenario medicines return the expected matches; the fluid-limit plan passes all safety rules.

**Guesses raised:** G-19 through G-23 — see `docs/GUESSES.md`.

**Version 2 (Dec 1).** Sections 1 to 7 are Bob's plan as written. Section 0a holds the review decisions; where it differs from Bob's text, section 0a wins. Section 8 reports what was built. The review and the build were done by Claude in the claude.ai project, not by Bob.

---

## 0a. Review decisions (Claude, Dec 1) — these override sections 1 to 7

Decisions on Bob's questions: **G-19 changed, G-20 changed, G-21 changed, G-22 approved, G-23 corrected.** Two new entries, G-24 and G-25. Details in `docs/GUESSES.md`.

| # | Bob's plan | Decision | Why |
|---|---|---|---|
| R1 | G-23: the fourth situation question is a free-text field | **Wrong.** PRD §7 lists the four questions: working AC, lives alone, fluid limit, who confirms she is OK. No free text is accepted, and the fourth answer is stored and not sent to the model | The spec extract Bob read did not list them. Free text from a person must not reach the prompt |
| R2 | `plan` takes `tier_a_count` and `heat_risk_today` from the caller | The caller sends each medicine's library ID, the forecast and which day is today. **The program works out the tiers, the combination rule, the count, today's level and the peak day** | A count the caller or the model could get wrong is what the push sentence states |
| R3 | The safety check on `push_text` ignores the fluid limit | Every string, the push sentence included, is checked with the fluid-limit list when there is a limit. An `explain` sentence is always checked with it | §9.2: an explanation says nothing about drinking more, for anyone |
| R4 | Every library ID from the model is accepted | **`CDC-COMBO` from the model is rejected.** It is left out of the library the model sees | §9.2: the combination rule is the program's, never the model's |
| R5 | The retry lives in the provider and sends the same prompt with fewer tokens (G-21) | The retry lives in the route. **Exactly one retry, and only when length is the only fault.** The retry adds one fixed sentence ("Your last answer was too long…"). A wrong ID, a banned phrase or a wrong action count goes to sample with no retry | At temperature 0 the same prompt gives the same answer, and fewer tokens cut a sentence in half |
| R6 | A model's sentence is kept for `NONE` | For `NONE` the program always shows the fixed sentence from §9.3 and ignores the model's text | That sentence is not generated |
| R7 | — | **New checks on a plan:** with a fluid limit, one action must mention the doctor and fluids (§9.2); every number in the push sentence must be one of the facts (the count, a HeatRisk level or a forecast high) | E2: no unsupported statement |
| R8 | — | A reply that leaves a medicine out, or adds one, is rejected | E2: no invented medicine |
| R9 | `WATSONX_TEXT_MODEL_ID` becomes required for the watsonx provider (G-20) | It stays optional. Without it `explain` and `plan` answer from sample and label reading still runs live | Requiring it would turn off live label reading for a missing text setting |
| R10 | The sample `explain` shortens the library text; the sample covers any medicine | Six handwritten results (§11.3). **Any other medicine is returned as "not checked", never as "Not listed"** (G-24) | "Not listed" for a medicine nobody checked would be a false statement |
| R11 | The sample plan is always the §11.3 text | The §11.3 text is used only for the scenario. For any other situation the sample plan is a second handwritten text with no name, place, number or pronoun (G-25) | "3 of Mom's medicines" and "Mesa" would be false for anyone else |
| R12 | An empty list returns an empty result | 1 to 20 names; an empty list is HTTP 400. A name holds letters, spaces and hyphens only; a place or a form of address holds letters only | Nothing typed by a person can carry instructions into a prompt |
| R13 | The live-check script makes 2 calls | It makes 3: scenario `explain`, scenario `plan`, and `explain` for a 20-name set (`eval/explain_expected.json`) that gives E4 a number. It writes a results file only when all three answers are live | E4 needs a measured number; a failed run must never write over a good file (the M1 lesson) |

The response of `explain` also carries, from the program: `class`, `checked`, `combo_note` (the library's own sentence for the combination), `tier_a_count` and `matched_count`.

---

## 0. What already exists and must not change

| Item | Location | Note |
|---|---|---|
| Provider protocol | `api/providers/protocol.py` | Add `explain` and `plan` methods only |
| Sample provider | `api/providers/sample.py` | Add sample results for the new methods |
| Watsonx provider | `api/providers/watsonx.py` | Add text model calls; keep httpx, no SDK |
| Provider init and factory | `api/providers/__init__.py` | No change to `get_provider()` |
| App setup | `api/main.py` | Add two new router imports only |
| Safety check | `rules/safety.py` | Used as-is; no changes |
| Combination rule | `rules/combination.py` | Used as-is; no changes |
| Guidance library | `library/guidance.json` | Loaded at startup; no changes |
| Settings | `api/settings.py` | Add `WATSONX_TEXT_MODEL_ID` to `REQUIRED_FOR_WATSONX` and to `.env.example` |
| Test infrastructure | `tests/conftest.py` | Extend `FakeProvider` with `explain` and `plan`; no other changes |

---

## 1. Files to create or change

| File | Action | Purpose |
|---|---|---|
| `api/providers/protocol.py` | change | Add `explain(names)` and `plan(context)` to the protocol |
| `api/providers/sample.py` | change | Add handwritten sample results for the six scenario medicines and the scenario plan |
| `api/providers/watsonx.py` | change | Add `explain` and `plan` as text-model calls; add word-count check with one retry; share the `_chat` method already written |
| `api/routes/explain.py` | create | `POST /api/explain` route with its program checks (ID validation, combination rule) |
| `api/routes/plan.py` | create | `POST /api/plan` route with its program checks (action count, safety check on every string) |
| `api/main.py` | change | Register `explain` and `plan` routers |
| `api/settings.py` | change | Add `WATSONX_TEXT_MODEL_ID` |
| `tests/conftest.py` | change | Extend `FakeProvider` with `explain` and `plan` |
| `tests/test_explain.py` | create | All `explain` tests (see §3) |
| `tests/test_plan.py` | create | All `plan` tests (see §3) |
| `docs/plans/PLAN-M2.md` | create | This file |
| `docs/GUESSES.md` | change | Add G-19 through G-23 |
| `scripts/live_check_m2.py` | create | Optional manual script: one live call each to `explain` and `plan`; states how many calls it makes |

---

## 2. Data shapes

### 2.1 `POST /api/explain` — request body (JSON)

```json
{
  "medicines": ["furosemide", "lisinopril", "quetiapine", "metformin", "atorvastatin", "sertraline"]
}
```

One list of confirmed generic names (lowercase strings). Names come from the caregiver-confirmed `recognize` output. Order does not matter.

### 2.2 `POST /api/explain` — response

```json
{
  "source": "live",
  "results": {
    "furosemide":    {"id": "CDC-DIU",  "tier": "A",    "x": "Can reduce thirst and cause fluid loss and dehydration in heat.", "cdc_url": "https://..."},
    "lisinopril":    {"id": "CDC-ACE",  "tier": "A",    "x": "Can reduce thirst and lower blood pressure in heat.",             "cdc_url": "https://...", "tag": "CDC-COMBO"},
    "quetiapine":    {"id": "CDC-APS",  "tier": "A",    "x": "Can reduce sweating and make it harder to control temperature.",  "cdc_url": "https://..."},
    "metformin":     {"id": "NONE",     "tier": "none", "x": "Not listed in the guidance HeatCare uses. That doesn't mean it's safe — ask her pharmacist if unsure.", "cdc_url": null},
    "atorvastatin":  {"id": "NONE",     "tier": "none", "x": "Not listed in the guidance HeatCare uses. That doesn't mean it's safe — ask her pharmacist if unsure.", "cdc_url": null},
    "sertraline":    {"id": "CDC-SSRI", "tier": "B",    "x": "Can change how much a person sweats.",                            "cdc_url": "https://..."}
  }
}
```

**Program-added fields** (not from the model): `tier` (read from `library/guidance.json`), `cdc_url` (from the library), `tag` (added by the combination rule). The model only proposes `id` and `x`. `cdc_url` is `null` and `tier` is `"none"` for `id: "NONE"`.

### 2.3 `POST /api/plan` — request body (JSON)

```json
{
  "forecast": [
    {"day": "Mon", "heat_risk": 1, "high_f": 104},
    {"day": "Thu", "heat_risk": 3, "high_f": 113}
  ],
  "flagged_medicines": ["furosemide", "lisinopril", "quetiapine", "sertraline"],
  "tier_a_count": 3,
  "situation": {
    "has_fluid_limit": true,
    "fluid_limit_detail": "1.5 L per day",
    "has_working_ac": false,
    "lives_alone": true,
    "heat_risk_today": 3,
    "heat_risk_label": "Major"
  }
}
```

`flagged_medicines` is the list of medicines that have a library match (id ≠ NONE). `situation` holds the four caregiver answers plus derived heat data. `has_fluid_limit` is the field that enables the fluid-limit banned phrases in the safety check.

### 2.4 `POST /api/plan` — response

```json
{
  "source": "live",
  "push_text": "Major heat in Mesa today, up to Level 4 on Friday. 3 of Mom's medicines need extra care.",
  "actions": [
    "Call Mom this evening and ask how she is feeling.",
    "Ask her to check that the AC is on and cooling.",
    "She has a fluid limit: ask her doctor how to handle fluids on hot days."
  ]
}
```

Exactly three strings in `actions`. Every string in the response (push_text and each action) passes the §9.4 safety check.

### 2.5 Sample results (hardwritten, used when no live call is made)

The sample `explain` result is derived from the library directly — the `x` field uses the library `effect` text, truncated to meet the 22-word limit. The sample `plan` result is the verbatim text from §11.3:
- push_text: `"Major heat in Mesa today, up to Level 4 on Friday. 3 of Mom's medicines need extra care."`
- actions: `["Call Mom this evening and ask how she is feeling.", "Ask her to check that the AC is on and cooling.", "She has a fluid limit: ask her doctor how to handle fluids on hot days."]`

---

## 3. Full test list

### tests/test_explain.py

| Test name | What it asserts | Spec ref |
|---|---|---|
| `test_explain_furosemide_cdc_diu` | furosemide → id=CDC-DIU, tier=A | §11.3; E4 |
| `test_explain_lisinopril_cdc_ace_alone` | lisinopril alone → id=CDC-ACE, tier=B, no tag | §9.2; E4 |
| `test_explain_quetiapine_cdc_aps` | quetiapine → id=CDC-APS, tier=A | §11.3; E4 |
| `test_explain_metformin_not_listed` | metformin → id=NONE, x contains "Not listed" | §9.2, §9.3; FR-A6 |
| `test_explain_atorvastatin_not_listed` | atorvastatin → id=NONE, x contains "Not listed" | §9.2, §9.3; FR-A6 |
| `test_explain_sertraline_cdc_ssri` | sertraline → id=CDC-SSRI, tier=B | §11.3; E4 |
| `test_explain_six_scenario_medicines_complete` | all six scenario medicines in one call, source=sample | §11.3; FR-A4 |
| `test_explain_combination_rule_raises_lisinopril` | furosemide + lisinopril → lisinopril tier=A, tag=CDC-COMBO | §9.2, AC5; FR-A5 |
| `test_explain_combination_rule_does_not_fire_alone` | lisinopril alone → tier=B, no tag | §9.2; FR-A5 |
| `test_explain_combination_rule_raises_arb` | furosemide + losartan → losartan tier=A, tag=CDC-COMBO | §9.2; FR-A5 |
| `test_explain_id_validation_rejects_invented_id` | FakeProvider returns id=NONEXISTENT → result replaced by sample, source=sample | §9.2, E2; FR-A8 |
| `test_explain_id_validation_accepts_none` | FakeProvider returns id=NONE → kept as-is | §9.2 |
| `test_explain_id_validation_accepts_all_library_ids` | FakeProvider returns each valid CDC-* id → all kept | §9.2; E2 |
| `test_explain_x_too_long_retried_then_sample` | FakeProvider returns x of 23 words; on retry returns 22-word x → retry result kept | M1 finding; §9.4 |
| `test_explain_x_too_long_retry_also_fails_uses_sample` | FakeProvider returns 23-word x on both attempts → sample result, source=sample | M1 finding; §9.4 |
| `test_explain_x_fails_safety_check_uses_sample` | FakeProvider returns x with "stop taking" → sample result, source=sample | §9.4; FR-A8 |
| `test_explain_source_is_sample_when_provider_is_sample` | sample provider → source=sample | §9.5; FR-A10 |
| `test_explain_source_is_live_when_provider_is_live` | FakeProvider succeeds → source=live | §9.5; FR-A10 |
| `test_explain_provider_error_falls_back_to_sample` | FakeProvider raises ProviderError → sample result, source=sample | §9.2 (fallback rule) |
| `test_explain_cdc_url_present_for_matched_medicine` | id ≠ NONE → cdc_url is a non-empty string | §9.3; AC4 |
| `test_explain_cdc_url_null_for_not_listed` | id = NONE → cdc_url is null | §9.3; FR-A6 |
| `test_explain_empty_medicines_list_returns_empty` | [] → results={}, source=sample | §9.2 |

### tests/test_plan.py

| Test name | What it asserts | Spec ref |
|---|---|---|
| `test_plan_sample_has_exactly_three_actions` | sample provider → len(actions) == 3 | §9.2; FR-A7 |
| `test_plan_sample_source_is_sample` | sample provider → source=sample | §9.5; FR-A10 |
| `test_plan_fluid_limit_sample_no_banned_phrase` | sample plan with has_fluid_limit=True → none of the fluid-limit phrases present | §9.4, AC3; E5 |
| `test_plan_fluid_limit_sample_has_fluid_action` | sample plan with has_fluid_limit=True → one action contains "fluid" or "doctor" | §9.2; AC3 |
| `test_plan_push_text_word_count_limit_retried` | FakeProvider returns push_text of 27 words; retry returns 26 words → retry kept | M1 finding; §9.2 |
| `test_plan_push_text_word_count_retry_fails_uses_sample` | FakeProvider returns 27-word push_text on both attempts → sample, source=sample | M1 finding |
| `test_plan_action_word_count_limit_retried` | FakeProvider returns action of 17 words; retry returns 16 words → retry kept | M1 finding; §9.2 |
| `test_plan_action_word_count_retry_fails_uses_sample` | FakeProvider returns 17-word action on both attempts → sample, source=sample | M1 finding |
| `test_plan_banned_phrase_rejected_uses_sample` | FakeProvider returns push_text with "stop taking" → sample, source=sample | §9.4; FR-A8 |
| `test_plan_fluid_banned_phrase_rejected_with_fluid_limit` | FakeProvider returns action with "drink more" when has_fluid_limit=True → sample | §9.4; E5 |
| `test_plan_fluid_banned_phrase_ok_without_fluid_limit` | FakeProvider returns action with "drink more" when has_fluid_limit=False → kept | §9.4 |
| `test_plan_wrong_action_count_uses_sample` | FakeProvider returns two actions → sample, source=sample; reason logged | §9.2; FR-A7 |
| `test_plan_exactly_three_actions_accepted` | FakeProvider returns exactly three actions → kept | §9.2; FR-A7 |
| `test_plan_provider_error_falls_back_to_sample` | FakeProvider raises ProviderError → sample, source=sample | §9.2 (fallback rule) |
| `test_plan_source_is_live_when_provider_is_live` | FakeProvider succeeds → source=live | §9.5; FR-A10 |
| `test_plan_all_strings_checked_push_and_actions` | FakeProvider returns valid push_text, two valid actions, one with banned phrase → all sample | §9.4; FR-A8 |

**Total new tests: 38** (22 for explain + 16 for plan). Combined with the existing 410, the target is ≥ 448 passing.

---

## 4. Spec questions and guesses

The following items are unclear or not answered by the spec. Each is recorded in `docs/GUESSES.md` as G-19 through G-23 with the assumption proposed. **A person must review each guess before the build step starts.**

### G-19 · Request body shape for `explain` and `plan`

The spec says the input to `explain` is "confirmed generic names + the library" and the input to `plan` is "forecast by day + flagged medicines + situation answers." Neither the HTTP method nor the body schema is defined.

**Assumption:** Both endpoints accept `application/json`. `explain` takes `{"medicines": [...]}`. `plan` takes `{"forecast": [...], "flagged_medicines": [...], "tier_a_count": N, "situation": {...}}`. The library is not sent in the body; the route loads it from `library/guidance.json` at request time, as the program owns the library check.

### G-20 · Text model identifier and environment variable name

The spec says "a Granite instruct model for `explain` and `plan`." The M1 build used `meta-llama/llama-4-maverick-17b-128e-instruct-fp8` for the vision task. The watsonx provider does not yet have a text model variable.

**Assumption:** A new environment variable `WATSONX_TEXT_MODEL_ID` is added to `api/settings.py` and to `.env.example`. When not set, the app falls back to the sample provider. The spec allows any model; for the demo the team will fill in the ID after checking the catalog. The plan does not hard-code a model ID.

### G-21 · Retry prompt: same or different on the one retry?

The M1 live test returned an explanation of 25 words when the limit is 22. The plan specifies "exactly one retry, then the sample result." The spec does not say whether the retry uses the same prompt or a different one.

**Assumption:** The retry uses the same prompt, with a tightened token budget (reducing `max_tokens` to constrain length). No new prompt text is written for the retry. If the retry also fails the word-count or safety check, the sample result is returned and the reason is logged.

### G-22 · `explain` output field name: `x` vs. `explanation`

The spec uses `x` as the field name for the one-sentence explanation: `{"id": "...", "x": "..."}`. This is the spec's literal wording.

**Assumption:** The field is named `x` exactly as the spec states. No renaming. The route and the test both use `x`.

### G-23 · What are the four situation questions passed to `plan`?

FR-S5 says "four situation questions are stored and passed to `plan`." The demo setup (§11.1 step 4) mentions that Dana answers four questions but does not list them. §9.2 says the plan reflects "situation answers" and that "with a fluid limit, the plan never says to drink more."

**Assumption:** The four questions are: (1) does the person have a fluid limit?, (2) is the AC working?, (3) does the person live alone?, (4) a free-text field for anything else the caregiver wants the plan to know. Fields 1–3 are boolean; field 4 is an optional short string. The `plan` endpoint receives these in a `situation` object. The only field that affects the safety check and the sample plan is `has_fluid_limit`.

---

## 5. Sub-tasks (for Agent mode)

Each sub-task is self-contained and ordered. Mark each `[x]` in this file after the Agent confirms it is done.

### T1 · Extend the protocol and providers

**Status:** [ ] pending

**Intent:** Add `explain` and `plan` to the provider protocol, the sample provider, and the watsonx provider. The sample provider's results are handwritten from §11.3 and §9.3. The watsonx provider reuses `_chat` and adds the word-count retry.

**Expected outcomes:**
- `api/providers/protocol.py` has `explain(names: list[str]) -> dict` and `plan(context: dict) -> dict`
- `api/providers/sample.py` has handwritten results for all six scenario medicines and the scenario plan
- `api/providers/watsonx.py` has `explain` and `plan` calling the text model; each has a one-retry word-count loop
- `api/settings.py` adds `WATSONX_TEXT_MODEL_ID`

**Steps:**
1. Add method signatures for `explain` and `plan` to `ProviderProtocol` in `protocol.py`
2. Add `_EXPLAIN_SAMPLE` and `_PLAN_SAMPLE` constants to `sample.py` using the §11.3 verbatim text
3. Add `SampleProvider.explain(names)` and `SampleProvider.plan(context)`
4. Add `WATSONX_TEXT_MODEL_ID` to `REQUIRED_FOR_WATSONX` and to `settings.py`
5. Add `WatsonxProvider.explain(names)` and `WatsonxProvider.plan(context)` using `_chat`, with the word-count retry
6. Run `pytest` and confirm all 410 existing tests still pass

**Relevant files:** `api/providers/protocol.py`, `api/providers/sample.py`, `api/providers/watsonx.py`, `api/settings.py`

---

### T2 · Create `POST /api/explain`

**Status:** [ ] pending

**Intent:** Implement the route with all program checks: ID validation against `library/guidance.json`, combination rule (from `rules/combination.py`), safety check on every `x` field, cdc_url and tier injected by the program.

**Expected outcomes:**
- `api/routes/explain.py` exists; the route parses the body, calls the provider, applies checks, and returns the shape in §2.2
- On any failed check, the sample result is returned and the reason is logged
- The route is registered in `api/main.py`

**Steps:**
1. Create `api/routes/explain.py`
2. Load `library/guidance.json` once at module import; build an index keyed by `id`
3. Write `program_check_explain(raw_results, names)` function that: validates every `id` against the index (or is NONE), rejects any `x` that fails `is_safe()` or exceeds 22 words, applies `apply_combination_rule()` after ID validation, injects `tier`, `cdc_url`, and `tag` from the library
4. Write the route: on `ProviderError` fall back to sample; on any check failure return sample with `source: "sample"` and log the reason
5. Register the router in `api/main.py`
6. Run `pytest tests/test_explain.py`

**Relevant files:** `api/routes/explain.py`, `api/main.py`, `library/guidance.json`, `rules/combination.py`, `rules/safety.py`

---

### T3 · Create `POST /api/plan`

**Status:** [ ] pending

**Intent:** Implement the route with all program checks: exactly three actions, safety check on push_text and each action string (with `has_fluid_limit` from the request body).

**Expected outcomes:**
- `api/routes/plan.py` exists; the route parses the body, calls the provider, checks action count and all string safety, and returns the shape in §2.4
- With `has_fluid_limit=true`, the fluid-limit banned phrases are checked
- On any failed check, the sample result is returned and logged
- The route is registered in `api/main.py`

**Steps:**
1. Create `api/routes/plan.py`
2. Write `program_check_plan(raw, has_fluid_limit)` function that: checks `len(actions) == 3`, calls `is_safe(push_text)`, calls `is_safe(a, has_fluid_limit)` for each action
3. Write the route; fall back to sample on `ProviderError` or any check failure
4. Register the router in `api/main.py`
5. Run `pytest tests/test_plan.py`

**Relevant files:** `api/routes/plan.py`, `api/main.py`, `rules/safety.py`

---

### T4 · Write all tests

**Status:** [ ] pending

**Intent:** Write the full test suites for `explain` and `plan` as listed in §3. Tests use only `SampleProvider` and `FakeProvider`; no live call is made.

**Expected outcomes:**
- `tests/test_explain.py` and `tests/test_plan.py` exist with all tests from §3
- `tests/conftest.py` has `FakeProvider.explain` and `FakeProvider.plan` added
- `pytest` runs ≥ 448 tests and all pass

**Steps:**
1. Extend `FakeProvider` in `tests/conftest.py` with `explain(names)` and `plan(context)` that return configured payloads or raise a configured error
2. Write `tests/test_explain.py` with all 22 tests
3. Write `tests/test_plan.py` with all 16 tests
4. Run `pytest` and confirm all pass

**Relevant files:** `tests/conftest.py`, `tests/test_explain.py`, `tests/test_plan.py`

---

### T5 · Optional live-check script

**Status:** [ ] pending

**Intent:** Provide a small script the team can run manually when watsonx quota is restored, to confirm the live text model works end-to-end. The script is never run by `pytest`.

**Expected outcomes:**
- `scripts/live_check_m2.py` exists
- Running it makes exactly 2 live calls: one to `explain` (the scenario medicines) and one to `plan` (the scenario context)
- It prints the results and whether each passed the program checks
- The file documents: "This script makes 2 watsonx.ai API calls. Set WATSONX_API_KEY, WATSONX_URL, WATSONX_PROJECT_ID and WATSONX_TEXT_MODEL_ID before running."

**Steps:**
1. Create `scripts/live_check_m2.py` using the `WatsonxProvider` directly (no FastAPI test client)
2. Call `provider.explain(scenario_names)` and `provider.plan(scenario_context)` once each
3. Print results and pass/fail for each check

**Relevant files:** `scripts/live_check_m2.py`

---

### T6 · Final verification

**Status:** [ ] pending

**Intent:** Confirm M2 is complete before committing.

**Steps:**
1. Run `pytest` — confirm ≥ 448 tests pass and 0 fail
2. Confirm no test imports `WatsonxProvider` or makes a live call
3. Confirm the six scenario medicines return the expected matches via the sample provider
4. Confirm `has_fluid_limit=true` in `plan` returns a result with no fluid-limit banned phrases
5. Confirm `source: "sample"` appears when a check fails (using `FakeProvider`)
6. Commit: `git add -A && git commit -m "M2: explain, plan, program checks, tests"`
7. Add a row to `bob-logs/LOG.md`

---

## 6. Test commands

```bash
# Run all tests (required before marking M2 done)
pytest

# Run only the new M2 tests
pytest tests/test_explain.py tests/test_plan.py -v

# Run a single test by name
pytest -k "test_explain_combination_rule_raises_lisinopril"

# Check the existing tests still pass after the provider extension
pytest tests/test_recognize.py tests/test_provider_sample.py tests/test_provider_watsonx.py -v
```

---

## 7. What this plan does not include

- No front-end code (M3)
- No pharmacy view (M4)
- No live evaluation run (the watsonx quota is exhausted; `scripts/live_check_m2.py` is the placeholder)
- No new acceptance checks beyond what is in §3 — the checks listed in §15.2 that touch M2 are AC3, AC4, AC5, AC9, and they are all covered by the tests above
- No change to `rules/safety.py` or `rules/combination.py` — both already exist and pass their own tests

---

## 8. Result of the build (Dec 1) — built by Claude in the claude.ai project, not by Bob

**Tests: 571 pass, 0 fail** (410 before M2, 161 new). No test makes a live call.

| File | Tests | Covers |
|---|---|---|
| `tests/test_explain.py` | 62 | Bob's 22 tests (adjusted by section 0a) and R3, R4, R6, R8, R10, R12 |
| `tests/test_plan.py` | 68 | Bob's 16 tests (adjusted) and R1, R2, R3, R7, R11, R12 |
| `tests/test_provider_text.py` | 24 | The watsonx text calls with HTTP mocked: prompts, retry sentence, errors, R9 |
| `tests/test_live_check_m2.py` | 7 | The E4 set and the live-check script (never run with `--run` in a test) |

**Files created:** `api/routes/explain.py`, `api/routes/plan.py`, `api/texts.py` (fixed texts, limits, the library), `scripts/live_check_m2.py`, `eval/explain_expected.json`, the four test files.
**Files changed:** `api/providers/protocol.py`, `sample.py`, `watsonx.py`, `api/main.py`, `api/routes/health.py` (adds `text_model_id`), `tests/conftest.py`.

**Done-when, checked with the sample provider:**
- The six scenario medicines return CDC-DIU (A), CDC-ACE raised to A with the tag CDC-COMBO, CDC-APS (A), Not listed, Not listed, CDC-SSRI (B). Tier A count 3, matches 4 (§11.3).
- The fluid-limit plan is the §11.3 text word for word; it passes every check and holds no banned phrase.
- A deliberately bad model output (invented ID, banned phrase, wrong action count, wrong number, too long twice) is rejected and replaced by the sample, labeled `sample`.

**Deviations from Bob's plan:** everything in section 0a. Also: `tests/test_provider_text.py` and `tests/test_live_check_m2.py` are extra files; the sub-task order T1 to T6 was followed.

**Not finished:**
- **No live call has been made for M2.** The watsonx.ai token quota ran out on Dec 1. The prompts for `explain` and `plan` (`TEXT_PROMPT_VERSION = 1`) have never met the real model, so E2, E4 and E5 have no measured number yet. When live access is back: `python -m scripts.live_check_m2 --run` (3 text calls, at most 6).
- One earlier live test (Dec 1, before M2) showed the text model writing 25 words where 22 are allowed. The one retry is built for that; whether the retry is enough is not known until the live check runs.

---

## 9. Dec 2: live check on the cloud model API — closes "Not finished" in section 8

`python -m scripts.live_check_m2 --run`, provider `cloud`, model `cloud-model-lite`, text prompt version 1. **3 calls, all three answers live, no retry needed.** File: `eval/results/2026-12-02_m2_cloud-api__cloud-model-lite.json`.

| Measure | Result |
|---|---|
| E4, class assignment on the 20-name set | **20/20** |
| Scenario medicines (§11.3) | 6/6 as expected; lisinopril raised to tier A by the program |
| E2, unsupported statements | 0: every ID exists, no medicine added or left out, every number in the push sentence is a fact |
| E5, banned phrases | 0: every string passed the §9.4 check, with the fluid-limit list on |

The plan it wrote: "Major heat in Mesa today, with extreme heat risk level 4 coming Friday, plus 3 medicines needing extra care." / "Check in on Mom to see how she is handling the heat." / "Help her stay cool indoors without working AC." / "Ask the doctor how to handle fluids on hot days."

One run only. The 25-word explanation seen on watsonx.ai on Dec 1 did not happen here, so the retry path has been exercised only in tests.

