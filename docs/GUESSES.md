# GUESSES.md — Unanswered spec questions and assumed answers

Each entry follows the pattern: **question → assumption**.
Every assumption is proposed here rather than decided silently (PROJECT-RULES.md rule 2).
A person must approve or correct each one before the build step starts.

**Status (2026-11-29): all eight reviewed and decided. See the Decided line under each entry.**
**Implementation status (2026-11-29): M0 build complete. All 124 tests green. No assumptions contradicted during implementation. One template wording deviation noted below (G-09).**

---

## G-01 · State-table row count: 31 or 35?

**Spec reference:** `docs/spec/01-escalation.md` §8.3; `AGENTS.md`.

**Question:** `AGENTS.md` says "31 rows (including 8a, 21a, 23a, 27a)", but the state table in §8.3 has rows 1–31 plus four lettered variants (8a, 21a, 23a, 27a) — 35 rows total.

**Assumption:** There are **35 rows**. `AGENTS.md`'s "31" is a copy error. Each of the 35 rows gets its own pytest test case.

**Decided: 35 rows. AGENTS.md corrected.** (person review, 2026-11-29)

---

## G-02 · Row 23 vs. row 23a when Rosa replies 1 during BACKUP_CHECKING

**Spec reference:** `docs/spec/01-escalation.md` §8.3 rows 23 and 23a.

**Question:** The scenario trace "Rosa replies 1 before Elena's callback" is requested in M0 tests. At that point Rosa's reason is `ac` (she replied 2 at 10:07, triggering row 3). Row 23 applies when the reason is `no_reply` or `unclear` and closes the episode as CONFIRMED. Row 23a applies when the reason is `ac`, `help` or a `backup_` reason — it does **not** close the episode; it adds a note and leaves the state unchanged.

**Assumption:** The trace exercises **row 23a** (reason `ac`, state unchanged, primary told "Rosa now says she's OK"). The episode is not auto-confirmed and must still be closed by a person. The test asserts state is unchanged (BACKUP_CHECKING) and actions include a "tell primary" notification but no CONFIRMED transition.

**Decided: approved. Also assert that row 23a does NOT cancel Elena's pending callback; she still checks on Rosa.** (person review, 2026-11-29)

---

## G-03 · Guardrail block in rows 6/9 when there is no primary contact

**Spec reference:** `docs/spec/01-escalation.md` §8.4 (G3, G4), §8.3 clarifications.

**Question:** When G3 (outside call window) or G4 (daily cap reached) blocks a call to the local contact in row 6 or 9, the spec says "the engine places no call, moves to NEEDS_PERSON and tells the primary if there is one." If there is no primary contact, what action does the engine return?

**Assumption:** The engine returns **no "tell primary" action** (there is nobody to tell). It still moves to NEEDS_PERSON. The returned actions list is empty except for the state transition. This is consistent with the note "'Tell the primary' is skipped when there is no primary contact."

**Decided: approved.** (person review, 2026-11-29)

---

## G-04 · "Request at 19:55" trace — exact sequence of events

**Spec reference:** `docs/spec/01-escalation.md` §8.3 row 27a; §8.4 G3.

**Question:** The build plan asks for a trace of "a request placed at 19:55". The spec says a request call placed inside the call window always has its retry and callback completed even after 20:00. But the 30-minute PRIMARY_ALERTED timer (from an earlier alert) would expire at 20:25. The question is: does the timer event at 20:25 still fire?

**Assumption:** The timer at 20:25 is a **call-window event** (row 27 / row 27a). Because the episode is already in BACKUP_CALLING (request placed at 19:55 → row 15 → BACKUP_CHECKING), row 27a applies. The 20:00 close-window event flags "Unresolved today" only if the episode is not confirmed by the time the already-promised retry/callback finishes. The trace exercises: request at 19:55 → Elena presses 1 at 19:56 (BACKUP_CHECKING) → callback at 20:16 → Elena presses 1 → CONFIRMED. The 20:00 close-window event is received during BACKUP_CHECKING and is handled by row 27a (let the callback finish; do not close the episode).

**Decided, corrected. The sentence about a 20:25 timer being a call-window event is withdrawn. When Dana taps Ask at 19:55 the episode leaves PRIMARY_ALERTED, so the 30-minute timer event that arrives later matches no row and does nothing (G1). Time line: Rosa replies 2 at 19:50; Dana taps Ask at 19:55; Elena presses 1 at 19:56; window closes at 20:00 (row 27a, unchanged); callback at 20:16; Elena presses 1; CONFIRMED by local contact.** (person review, 2026-11-29)

---

## G-05 · Privacy check: "air conditioning" exception

**Spec reference:** `docs/spec/01-escalation.md` §8.6.

**Question:** The privacy check bans the whole word `condition` and `conditions`. The spec explicitly notes `"air conditioning" does not match`. Is the exception implemented by checking whole-word boundaries (so `conditioning` ≠ `condition`) or by an explicit allow-list?

**Assumption:** Use **whole-word boundary matching** for `condition` and `conditions`. The word `conditioning` does not match because it is not a whole-word occurrence of `condition`. No explicit allow-list is needed.

**Decided: approved.** (person review, 2026-11-29)

---

## G-06 · Guidance library class names used in the privacy check

**Spec reference:** `docs/spec/01-escalation.md` §8.6; `docs/spec/02-ai-layer.md` §9.3.

**Question:** The privacy check bans "any class name in the guidance library." The library lists nine classes (Diuretic, ACE inhibitor, ARB, Antipsychotic, SSRI antidepressant, Anticholinergic antihistamine, Lithium, Beta blocker, plus the combination label "ACE inhibitor or ARB with a diuretic"). Are these the exact strings to ban, or should the check use stems?

**Assumption:** Ban the **exact class strings** as they appear in `guidance.json` (e.g., `diuretic`, `ACE inhibitor`, `ARB`, `antipsychotic`, `SSRI`, `anticholinergic`, `antihistamine`, `lithium`, `beta blocker`), case-insensitively. Each multi-word class is treated as a single phrase. The combination label is not a separate class name to ban; its components (`ACE inhibitor`, `ARB`) are already in the list.

**Decided: approved, with whole-word matching for every class term (so "ARB" never matches inside another word). The code loads the terms from guidance.json, not only the tests.** (person review, 2026-11-29)

---

## G-07 · Walter scenario traces — which episode to use for the two calls

**Spec reference:** `docs/spec/03-demo-scenario.md` §11.1 step 7 (10:00 call), step 11 (12:00 call).

**Question:** In the demo, Walter receives two separate calls: row 1 at 10:00 (SCHEDULED → AWAITING_ELDER), then row 8a at 12:00 (no reply, no primary → still AWAITING_ELDER), then the 12:00 call goes unanswered (row 10, no primary, no local contact → NEEDS_PERSON). The "Walter never answers" trace spans three engine events. Should the M0 test create one episode and feed three events, or create separate episodes per call?

**Assumption:** One episode, three sequential `step()` calls. The episode is created in SCHEDULED state and the events are fed in order: (1) `checkin_due`, (2) `retry_due_no_reply`, (3) `call_unanswered_no_primary_no_local`. This matches the stateless-function design where the caller owns the episode.

**Decided: one episode, three step() calls, but event names must not encode conditions. Use generic events (checkin_due, retry_due, elder_call_unanswered). Whether a primary or local contact exists is read from the episode.** (person review, 2026-11-29)

---

## G-08 · "Rosa never replies and Dana does nothing" trace — end state

**Spec reference:** `docs/spec/01-escalation.md` §8.3 rows 8, 13, 14, 27; `docs/spec/03-demo-scenario.md`.

**Question:** Rosa has a primary (Dana) and a local contact (Elena). If Rosa never replies and Dana takes no action by 12:30, the trace goes: row 1 → AWAITING_ELDER, row 8 (12:00 no reply, has primary) → PRIMARY_ALERTED, row 13 (30 minutes no action by primary, local contact opted in, inside window) → BACKUP_CALLING. But the branch table in §11.4 says "Rosa does not reply and Dana takes no action by 12:30 → 34 / 5 / 1" with Rosa in "No response." For the M0 test, we only need to trace through the engine rows, not close the episode. What is the state at 12:30 (90 minutes after the check-in with no caregiver action)?

**Assumption:** At 12:30, Dana has not acted. The 30-minute timer from 12:00 fires at 12:30 (row 13 → BACKUP_CALLING, Elena is called). The M0 trace stops there: state is BACKUP_CALLING, actions include the automatic call to Elena and the "you haven't responded, so we called Elena" message to Dana.

**Decided: approved. At 12:30 the state is BACKUP_CALLING with reason no_reply, shown as "No response" in the pharmacy view (matches the 34 / 5 / 1 branch).** (person review, 2026-11-29)

---

## G-09 · `{who}` template for caregiver-tapped variant hard-codes "Dana"

**Spec reference:** `docs/spec/01-escalation.md` §8.5, `{who}` caregiver-tapped variant.

**Question:** The spec example shows `"Dana asked us to call you about Rosa"`. The plan (B6 test `test_templates_have_no_hard_coded_names`) requires that no stored template contain the string "Dana", "Rosa", "Elena" or "Walter". The spec example is demo-scenario specific, not a template literal.

**Assumption:** The `{who}` caregiver-tapped template uses `{primary}` and `{elder}` placeholders: `"{primary} asked us to call you about {elder}"`. This matches the spec's intent (the template is rendered with the actual names at call time) and passes the no-hard-coded-names test.

**Decided: approved during implementation.** The spec example uses demo names for clarity; the template itself must use placeholders. (M0 build, 2026-11-29)

**Confirmed by person review, 2026-11-29.**

---

## G-10 · `granite-vision-3-3-2b` requires a deployment, not a direct model_id call

**Spec reference:** `docs/spec/02-ai-layer.md` §9.5; `docs/HeatCare-Bob-Build-Brief-v2-20261125.md` §8 (D1).

**Question:** The IBM watsonx.ai documentation (retrieved 2026-11-29) lists `granite-vision-3-3-2b` exclusively as a **deploy on demand** model. Its curated deploy-time model ID is `ibm/granite-vision-3-3-2b-curated`. Deploy-on-demand models are **not** inferenced by their model ID directly; they require creating a deployment first and then calling the deployment endpoint (`/ml/v1/deployments/{deployment_id}/text/chat`). The `watsonx` provider implementation must therefore accept either (a) a pre-created `deployment_id` environment variable pointing to a live deployment, or (b) fall back to the `sample` provider when no deployment ID is set.

**Assumption:** The `watsonx` provider accepts a `WATSONX_DEPLOYMENT_ID` environment variable for the vision model. If not set, the provider logs a warning and returns the sample result with `source: "sample"`. The `.env.example` lists `WATSONX_DEPLOYMENT_ID` as optional. This keeps the abstraction clean: the caller never needs to know whether the model is called directly or through a deployment.

**Decided (person review, 2026-12-01): changed.** No deployment. Granite Vision 3.3 is deploy-on-demand and billed by the hour, so it is not used. The vision model is called directly by model ID from `WATSONX_VISION_MODEL_ID` (default `meta-llama/llama-4-maverick-17b-128e-instruct-fp8`, verified live on Dec 1). `WATSONX_DEPLOYMENT_ID` is dropped. See PLAN-M1 section 0.

---

## G-11 · Granite vision model image limit: one image per request

**Spec reference:** `docs/spec/02-ai-layer.md` §9.1; `docs/spec/03-demo-scenario.md` §11.1 step 2.

**Question:** The watsonx.ai chat API documentation states "Add one image per chat." Step 2 of the demo sends "six bottle photos." The `recognize` endpoint receives a list of files. Should the provider make one API call per image, or bundle them?

**Assumption:** The `watsonx` provider makes **one API call per image** in the list. Each call returns one recognition object. The endpoint collects the results and returns them as a list. This is consistent with the one-image-per-chat limit and with the output shape in §9.1 (one object per medicine).

**Decided (person review, 2026-12-01): approved.** One call per image; confirmed against the live API.

---

## G-12 · Eval script image generation: PIL/Pillow vs. external tool

**Spec reference:** `docs/spec/05-acceptance.md` §15.1 E8; `docs/HeatCare-Bob-Build-Brief-v2-20261125.md` §5.

**Question:** The eval script must draw at least 20 synthetic label images. The spec does not specify which library to use. No image library is listed in the brief's stack.

**Assumption:** Use **Pillow** (`Pillow>=10.0`) to generate synthetic PNG images. Pillow is a pure-Python dependency with no build step, consistent with the project's "no build step" rule (which applies to the front end; Python packages are allowed). The script is `eval/gen_labels.py` and the generated images go in `eval/images/`. Pillow is added to `requirements.txt`.

**Decided (person review, 2026-12-01): approved.** Images must not carry a category tag, hidden letters are never drawn, and blurred labels must be truly illegible (PLAN-M1 section 0, R8–R10).

---

## G-13 · Eval results file format: JSON vs. CSV

**Spec reference:** `docs/spec/05-acceptance.md` §15.1 E8; `docs/HeatCare-Bob-Build-Brief-v2-20261125.md` §6.

**Question:** The spec says the runner "writes a results file named with the date and the model ID." The format is not specified.

**Assumption:** The results file is **JSON** (`eval/results/YYYY-MM-DD_<model-id>.json`). JSON is readable without a tool, can be committed as-is, and is easy to parse in a future analysis step. The file contains: `date`, `model_id`, `name_accuracy`, `abstention_rate`, `hidden_names_completed` (the gate metric), and a per-label breakdown list.

**Decided (person review, 2026-12-01): approved, with additions.** The file also records provider, `source` per label, whether the second opinion was on, a per-category breakdown and the dictionary baseline. `/` in the model ID becomes `__` in the file name. The gate is claimed only on a live run (PLAN-M1 section 0, R6, R7, R14).

---

## G-14 · `POST /api/recognize` request shape: file upload or base64 JSON

**Spec reference:** `docs/spec/02-ai-layer.md` §9.1; `docs/spec/04-architecture.md` §14.1.

**Question:** The spec shows the output shape for `recognize` but not the request shape. The front end will send bottle photos. Should the endpoint accept `multipart/form-data` file uploads or a JSON body with base64-encoded images?

**Assumption:** The endpoint accepts **`multipart/form-data`** with one or more `files` fields (FastAPI `UploadFile`). This is the standard FastAPI pattern for file uploads, matches how a browser would send photos, and avoids the payload size inflation of base64 JSON. The watsonx provider internally encodes each file to base64 before the API call.

**Decided (person review, 2026-12-01): approved.** 1 to 6 files, 5 MB each, PNG or JPEG.

---

## G-15 · What the other fields show when a name is refused

**Spec reference:** `docs/spec/02-ai-layer.md` §9.1; `docs/spec/05-acceptance.md` §15.2 check 2.

**Question:** The program check forces `standard_name` to null. The spec does not say what happens to `label_text` and `note`. On Dec 1 the model wrote the name it had guessed into its note ("…obscured, but the name is SERTRALINE"). Shown as it is, the system would still be filling in a hidden name.

**Assumption:** For a refused result the note is always the fixed sentence "Name is partly hidden or unclear"; the model's note is not shown. `label_text` is kept only when it marks the gap (… or another masking mark) and does not contain the name the model proposed; otherwise it becomes "…" followed by the strength. A flag that is anything other than the JSON value `false` counts as true. When every letter was reported visible and the model simply gave no name, `label_text` is kept and the note is "Medicine name was not recognised". The evaluation counts `hidden_names_shown_in_any_field` next to the gate number.

**Status: proposed by Claude Code during the M1 build (2026-12-01). Implemented and tested.**

**Decided (review in the claude.ai project, 2026-12-01): approved.** A refused name must not appear in any field.

---

## G-16 · Which vision model, and is the second call on by default?

**Spec reference:** `docs/spec/02-ai-layer.md` §9.5; `docs/spec/05-acceptance.md` E8; PLAN-M1 R4, R15.

**Question:** R15 says to keep the model that completes zero hidden names, and the more accurate one if both do. R4 says the second call is off unless `RECOGNIZE_SECOND_OPINION=1`. The evaluation of Dec 1 (PLAN-M1 section 8): llama-4-maverick completes one hidden name without the second call (label-15) and none with it, at 19/19 names; model-b completes none without it, at 17/19, and refuses the scenario bottle-3.

**Assumption:** Keep `meta-llama/llama-4-maverick-17b-128e-instruct-fp8` **with the second call**, and make the second call the default (only `RECOGNIZE_SECOND_OPINION=0` turns it off), so that a forgotten variable cannot bring back the unsafe behavior. `watsonx/model-b-24b-instruct` is the fallback. Cost: two model calls per photo instead of one.

**Status: proposed by Claude Code (2026-12-01). The results file for this configuration was lost and must be produced again before the gate is claimed for it (PLAN-M1 section 8, "Not finished").**

**Decided (review in the claude.ai project, 2026-12-01): approved as the target configuration** (llama-4-maverick, second call on by default; model-b as fallback). The gate is not claimed for it until run 6 is repeated and its results file is committed. Until then the only gate-passing configuration with a file on record is model-b without the second call (run 4).

---

**Update, Dec 2 (user's decision):** the live demo runs on the cloud model API (`cloud-model-lite`, second call on), because the watsonx.ai trial quota is used up and the organizers allow any model. The gate was run again on that configuration and passed (PLAN-M1 section 9). The watsonx.ai provider stays in the code as an alternative.

---

## G-17 · The evaluation labels differ from the table in PLAN-M1 §3.5

**Spec reference:** `docs/spec/05-acceptance.md` E8; PLAN-M1 R8, R17.

**Question:** R17 adds the six scenario bottles to the evaluation set. Six rows of the plan's table show exactly the same text as those bottles, so 12 of 26 images would have been six pairs of duplicates.

**Assumption:** Replace the six duplicated rows with other medicines of the same category (PLAN-M1 section 8, deviation 4). The set is 20 labels plus 6 bottles: 9 clear, 5 brand, 5 misspelled and handwritten, 5 partly hidden, 2 blurred; 19 readable and 7 not.

**Status: decided by Claude Code during the M1 build (2026-12-01).**

**Decided (review in the claude.ai project, 2026-12-01): approved.**

---

## G-18 · Upload errors and extra health fields

**Spec reference:** `docs/spec/04-architecture.md` §14.1, §14.2; G-14.

**Question:** G-14 sets the limits (1 to 6 files, 5 MB each, PNG or JPEG) and not the replies when a limit is broken. §14.2 says the health check reports the provider and whether a live call succeeded; the runner also needs the model ID to name the results file.

**Assumption:** More than 6 files → HTTP 400; a file over 5 MB → 413; a file that is not PNG or JPEG → 415, decided from the file's first bytes and not its name; no file → 422 (FastAPI's default). No model call is made for a rejected upload. `GET /api/health` returns three more fields: `model_id`, `second_opinion`, `prompt_version`.

**Status: decided by Claude Code during the M1 build (2026-12-01).**

**Decided (review in the claude.ai project, 2026-12-01): approved.**

---

---

## G-19 · Request body shape for `explain` and `plan`

**Spec reference:** `docs/spec/02-ai-layer.md` §9.2; `docs/spec/02-ai-layer.md` table row AI-2 and AI-3.

**Question:** The spec says the input to `explain` is "confirmed generic names + the library" and the input to `plan` is "forecast by day + flagged medicines + situation answers." Neither the HTTP method nor the JSON body schema is defined anywhere.

**Assumption:** Both endpoints accept `application/json` POST bodies. `explain` takes `{"medicines": ["furosemide", "lisinopril", ...]}`. `plan` takes `{"forecast": [...], "flagged_medicines": [...], "tier_a_count": N, "situation": {"has_fluid_limit": bool, "has_working_ac": bool, "lives_alone": bool, "heat_risk_today": int, "heat_risk_label": str, "fluid_limit_detail": str|null}}`. The library is not sent in the body; the route loads it from `library/guidance.json`, since the program owns ID validation.

**Status: proposed by Bob during M2 plan (2026-12-01). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-01): changed.** `explain` takes `{"medicines": [1 to 20 names]}`; a name holds letters, spaces and hyphens only; an empty list is HTTP 400. `plan` takes `forecast` (1 to 7 days: `day`, `heat_risk` 0–4, `high_f`), `today` (one of the days), `medicines` (each `name` and the library `id` that `explain` returned), `situation` and `person` (`called`, `city`, `pronoun`). The caller does **not** send `tier_a_count`, today's level or its label: the program works them out, with the combination rule. See PLAN-M2 section 0a, R2 and R12.

---

## G-20 · Text model identifier and environment variable name

**Spec reference:** `docs/spec/02-ai-layer.md` §9.5; `docs/HeatCare-Bob-Build-Brief-v2-20261125.md` §8 (D1).

**Question:** The spec says "a Granite instruct model for `explain` and `plan`." The M1 build used `meta-llama/llama-4-maverick-17b-128e-instruct-fp8` for the vision task. The watsonx provider does not yet have a variable for the text model, and no model ID has been confirmed for the instruct use-case.

**Assumption:** Add a new environment variable `WATSONX_TEXT_MODEL_ID` to `api/settings.py` and to `.env.example`. When not set, the app falls back to the sample provider for `explain` and `plan`. The build does not hard-code a model ID; the team fills it in after checking the catalog. The spec allows any model (§9.5 note).

**Status: proposed by Bob during M2 plan (2026-12-01). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-01): changed.** The variable is `WATSONX_TEXT_MODEL_ID` (already in `.env.example`; the team's value is `ibm/granite-4-h-small`, confirmed in the account's catalogue on Dec 1). It is **not** added to the required settings: without it `explain` and `plan` answer from sample and label reading still runs live. See PLAN-M2 section 0a, R9.

---

## G-21 · Retry prompt: same or different on the one retry after a word-count failure?

**Spec reference:** `docs/spec/02-ai-layer.md` §9.2; M1 prompt finding (ibm/granite-4-h-small returned 25 words; limit is 22).

**Question:** The M2 build plan specifies "exactly one retry, then the sample result" for every word-count failure. The spec does not say whether the retry sends the same prompt or a different one (e.g., with an explicit word-count instruction added).

**Assumption:** The retry sends the same prompt with a tightened `max_tokens` budget (reducing it by roughly 30%) to constrain length. No new prompt text is written for the retry. If the retry also fails the word-count or safety check, the sample result is returned and the reason is logged at WARNING level.

**Status: proposed by Bob during M2 plan (2026-12-01). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-01): changed.** The retry is made by the route, exactly once, and only when length is the only fault. It sends the same prompt plus one fixed sentence saying the last answer was too long and giving the limit. The token budget is not lowered: that would cut a sentence in half, and at temperature 0 the same prompt alone would give the same answer. A wrong ID, a banned phrase, a wrong number or a wrong action count goes to sample with no retry. See PLAN-M2 section 0a, R5.

---

## G-22 · `explain` output field name: `x` versus `explanation`

**Spec reference:** `docs/spec/02-ai-layer.md` §9.2.

**Question:** The spec uses `x` as the field name for the one-sentence explanation: `{"id": "...", "x": "..."}`. This is unusual as a field name. Is this the spec's intent, or is it a shorthand in the PRD prose that the implementation should expand to something clearer like `explanation`?

**Assumption:** The field is named `x` exactly as the spec states. The spec is the source of truth (project rule 1). No renaming. The route and all tests use `x`.

**Status: proposed by Bob during M2 plan (2026-12-01). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-01): approved.** The field is `x`, as in §9.2.

---

## G-23 · What are the four situation questions passed to `plan`?

**Spec reference:** `docs/spec/07-requirements.md` FR-S5; `docs/spec/02-ai-layer.md` §9.2; `docs/spec/03-demo-scenario.md` §11.1 step 4.

**Question:** FR-S5 says "four situation questions are stored and passed to `plan`." Step 4 of the demo says "four questions answered" but does not list them. §9.2 mentions "situation answers" and that the plan reflects them, particularly the fluid-limit case.

**Assumption:** The four questions are: (1) does the person have a fluid limit? (boolean), (2) is the AC working? (boolean), (3) does the person live alone? (boolean), (4) anything else the caregiver wants the plan to know (optional short string). These four map directly to the scenario data in §11.3: Rosa has a fluid limit (yes), AC working until Thursday (no on Thursday), lives alone (yes). The only field that affects the safety check is `has_fluid_limit`. The plan endpoint receives these in a `situation` object.

**Status: proposed by Bob during M2 plan (2026-12-01). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-01): corrected.** PRD §7 lists the four questions: Is there working air conditioning? Does she live alone? Does her doctor limit fluids? Who confirms she is OK (default: me)? The spec extract Bob read did not include that line. There is no free-text field. `situation` holds `has_working_ac`, `lives_alone`, `has_fluid_limit` and `confirmer` (`caregiver` or `self`); the first three go to the model and `confirmer` is stored only. See PLAN-M2 section 0a, R1.

---

## G-24 · What the sample provider says about a medicine it has no result for

**Spec reference:** `docs/spec/02-ai-layer.md` §9.3, §9.5; `docs/spec/03-demo-scenario.md` §11.3.

**Question:** Sample results are handwritten for the six scenario medicines. When a live call fails and the list holds another medicine, the sample has nothing to say about it. Bob's plan returned `NONE`, which the interface shows as "Not listed in the guidance HeatCare uses".

**Assumption:** For a medicine with no handwritten result the response has `id: "NONE"`, `tier: "none"`, `checked: false` and the fixed text "Sample results cover only the six scenario medicines. This medicine was not checked." It is never shown as "Not listed", because nobody checked it. Every result carries `checked`; only the sample provider can set it to false, a model cannot.

**Status: decided by Claude during the M2 build (2026-12-01).** The M3 interface must show a "not checked" medicine differently from a "not listed" one.

---

## G-25 · The sample plan outside the scenario

**Spec reference:** `docs/spec/03-demo-scenario.md` §11.3; `docs/spec/02-ai-layer.md` §9.2.

**Question:** The sample plan in §11.3 names Mesa, Friday, Mom and "3 of Mom's medicines", and says she has a fluid limit. If a live call fails for any other situation, that text would state things that are not true.

**Assumption:** The §11.3 text is returned only when the facts are the scenario's (Mom, Mesa, a fluid limit, three tier A medicines, level 3 today, level 4 on Friday). Otherwise the sample plan is a second handwritten text with no name, place, number or pronoun: "Dangerous heat is in the forecast. Please check in today." with the actions "Call today and ask how things are going.", "Ask whether the AC is on and cooling." and, with a fluid limit, "There is a fluid limit: ask the doctor how to handle fluids on hot days."; without one, "Ask a pharmacist any questions about medicines and heat." Both texts pass every program check and are labeled `sample`.

**Status: decided by Claude during the M2 build (2026-12-01).**



---

## G-26 · What image files does the browser send to `POST /api/recognize` for the simulated bottles at step 2?

**Spec reference:** `docs/spec/03-demo-scenario.md` §11.1 step 2; `docs/spec/02-ai-layer.md` §9.1; G-14.

**Question:** Step 2 is "six bottle photos are read." The endpoint accepts `multipart/form-data` file uploads (G-14). In the demo the photos are simulated. The spec does not say whether the front end sends actual PNG files (shipped in `scenario/images/`) or sends the sample results directly without calling the endpoint.

**Assumption:** The browser calls `POST /api/recognize` with the actual simulated PNG files. Six small PNG files are created in `scenario/images/` (one per bottle) with the label text visible on a plain background. For bottle-6, the label shows "SER…LINE 50 MG" with the middle letters obscured. This is consistent with the M1 evaluation images (G-12) and means the demo exercises the real endpoint. The sample provider returns its fixed results regardless of what image bytes it receives, so the demo works without live credentials.

**Status: proposed by Bob during M3 plan (2026-12-02). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-02): changed.** The browser does call `POST /api/recognize` with real image files, so the demo exercises the endpoint. It sends the six images that already exist in `web/assets/` (the same files the evaluation reads as bottle-1 to bottle-6); no second set is created.

---

## G-27 · When does the stage background color update to reflect the heat level?

**Spec reference:** `docs/spec/03-demo-scenario.md` §11.3 (level names and colors); `docs/spec/06-ui.md` §13; `docs/spec/07-requirements.md` FR-D1.

**Question:** The forecast runs from Level 1 (Mon) to Level 4 (Fri). The spec lists four heat-level colors (yellow, orange, red, magenta). The spec does not say which element changes color or at which step the change happens.

**Assumption:** The demo header / stage accent color changes at the step that corresponds to a new heat level being shown. Specifically: step 5 (Level 2 alert, Tue 06:00) → orange accent; step 6 (Level 3, Thu 06:00) → red accent; step 13 (forecast falls to Level 2) → back to orange. The color is applied to the stage header and to the forecast badge, never as the sole indicator (§11.3: "Always show the number and the word, never color alone").

**Status: proposed by Bob during M3 plan (2026-12-02). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-02): approved.** The stage glow, the level badge and the caregiver app's header follow the HeatRisk level of the day each step shows: Level 1 for steps 1 to 4, Level 2 at step 5, Level 3 from step 6 to 12, Level 2 at step 13. The level is always written as number and word.

---

## G-28 · Does the pharmacy counts card at step 12 appear in the caregiver app panel or as the separate pharmacy view panel?

**Spec reference:** `docs/spec/03-demo-scenario.md` §11.1 step 12; `docs/spec/04-architecture.md` §14.1; `docs/spec/07-requirements.md` FR-P1–P3.

**Question:** Step 12 says "Pharmacy view: 40 enrolled, 35 confirmed, 4 no response, 1 needs help." The spec lists the pharmacy view as a separate panel in the `web/` layout alongside the caregiver app and the call cards. The demo path shows all panels updating together. It is unclear whether step 12 switches the visible panel to the pharmacy view or adds a summary card in the existing caregiver app panel.

**Assumption:** Step 12 switches the demo's active view to the pharmacy panel. The demo controls bar has a "Pharmacy" tab that becomes active at step 12. This matches the spec's description of the pharmacy view as a separate item and gives the presenter the clearest transition. The pharmacy panel remains visible for step 12 and the caregiver panels come back for step 13.

**Status: proposed by Bob during M3 plan (2026-12-02). Awaiting person review.**

**Decided (review in the claude.ai project, 2026-12-02): approved.** Step 12 switches the stage to the pharmacy view and step 13 switches back. The view can also be opened at any time with the Family / Pharmacy switch in the header, and it then shows the state the episodes are in at that moment.

---

## G-29 · How is the HeatCare logo drawn and placed?

**Spec reference:** none (the logo was chosen on 2026-12-07: "Human-Bridge H", two rounded bars joined by a teal comet).

**Question:** The approved logo existed only as a picture. The product needs vector files, a word in a font nobody has to install, an icon that reads at 16 px, and a rule for where the teal may be used.

**Decisions:**
- The mark is hand-written SVG (`web/assets/brand/`, drawn by a script, no tracing). The glow is made of gradients, not filters, so it looks the same in Safari.
- The word "HeatCare" is drawn as shapes (outlines of Outfit SemiBold, the closest open geometric face to the picture), so every computer shows the same letters. No font is loaded.
- The favicon is a simpler drawing on its own dark tile (no glow, no fading tail, heavier lines): the light bars of the full mark disappear on a light tab bar.
- Files are used as images (`<img>`), not pasted inline, so the ids inside one file can never clash with another copy.
- In a circle or a square the two bars are centred exactly; the dot and the tail are not counted (the person's choice, 2026-12-08, after seeing both).
- The logo stands for the product (top bar, Dana's app, the opening card, the narrow-window notice, the avatar of HeatCare's calls and texts). On the stage HeatCare acting is still the teal light. The brand teal is the same teal as that light and is never used for a heat level.
- A second logo kit made later (Cloud, v2) was compared and not adopted: its mark cut a round notch into the right bar, its word was live text in a font the page does not load, and its dark logo as a favicon lost the bars on a light tab.

**Status: decided by Claude with the person (2026-12-07 and 2026-12-08).**

---

## G-30 · What may a first-time visitor do when it is somebody's turn in the story?

**Spec reference:** none (hand-off audit of 2026-12-08: the stage becomes a link people open alone, with no presenter).

**Question:** A visitor who does not follow the guide could reach a screen with nothing left to press. Random-click runs found three ways: pressing the greyed "Next event" again and again moved the clock past the whole story (no ending screen); closing the phone of the person whose turn it was left no hint how to go on; a phone opened by clicking a person could lie under the choice card.

**Decisions:**
- While a person in the story has the next move, "Next event" is greyed and the clock waits. A press makes the guide's line hop once, so the eye goes back to it. Every "nobody answers" path already has its own button (No answer, Don't pick up, Let it ring, the pharmacist's "nothing logged"), so no ending is lost. Shift+click still moves the clock, for whoever presents.
- The phone of the person whose move it is stays open: its × is hidden until they have answered, and a click on the person does not close it.
- The choice card has the stage to itself: a phone opened by hand waits until the choice is made.

**Status: decided by Claude during the audit (2026-12-08); reported to the person.**

---

## G-31 · What do the three numbers on Dana's "needs follow-up" card do?

**Spec reference:** PRD 0.8.3 §10 (the pharmacist logs "Reached — needs follow-up"; the family is told and given places to call).

**Question:** On the card "Mom's pharmacist says she needs follow-up." the pharmacy call and the two place calls (a 211 ride, the City of Mesa's AC loaner) only played a simulated call and came back to the same card. Nothing was kept, the ending was the same whatever was called, and the lead said "Call her first" although the demo has no button for calling Mom.

**Decisions (the person chose this option, 2026-12-08):**
- The card has three steps. First only the pharmacy can be called. After that call the card shows what the pharmacist told Dana (so the call has a result), and the two places open.
- Dana calls one place, once: it is ticked and the other steps back. "I've arranged help" wakes up only then. The button stays: HeatCare cannot know how a call went, so a person says when help is arranged.
- The place she called is the ending (cooling-center picture or AC-loaner picture) and is named in the closing line, as on the AC line and on Walter's street. No new pictures.
- The same "one place, the other steps back" rule now holds on the card for Rosa's AC.
- The calls are kept on the server (`extra["calls"]`, action `dana ring`), so Undo takes back one call. The upgrade engine is not touched: these are a person's actions after the engine's last word.

**Status: decided with the person (2026-12-08).**

---

## G-32 · How does a visitor see that a call is a second call, some minutes later?

**Spec reference:** PRD 0.8.3 rows 17, 18 (the request to the local contact is tried twice), the call back (tried twice), Walter's second call at 12:00.

**Question:** When Elena did not pick up, the call 10 minutes later looked exactly like the first one: same screen, same line above the stage. It read as "I just hung up and it rings again" (the person, 2026-12-08). Only the small clock had changed.

**Decisions:**
- A call that follows one nobody picked up the same day carries when that was and how long ago (`pending[who]["again"]`, worked out in the demo layer from the feed; the engine is not changed).
- Elena's phone shows the missed call as a phone lists it ("Missed call · HeatCare · 10:00") and, under the caller, "Second call · 10 minutes later". Walter's landline display gets the second line only ("Second call · 2 hours later"): a landline lists no missed calls.
- The line above the stage is a different sentence for the second call: who did not pick up, when, and how much later this call is.
- The same holds for all three places a call comes again: the request to Elena, the call back to Elena, Walter's 12:00 call.
- Not done: a "10 minutes later" tag on every clock move. The eye is on the phone that opens, and a passing tag is missed (offered to the person as an option).

**Status: decided with the person (2026-12-08).**

---

## G-33 · Where does a public link start when somebody opens it again?

**Spec reference:** none (the public try-it link, one story per visitor, `HEATCARE_SESSIONS=visitor`).

**Question:** The visitor's story is kept by a cookie for two hours, so opening the link again resumed in the middle of the story (the curtain opened on Rosa's text). The person expected a link to start from the beginning (2026-12-08).

**Decisions (the person's choice):**
- On a public link every opening and every reload starts at the curtain and the title card: the stage resets this visitor's story before its first draw. Progress in a story is lost on reload; that is accepted.
- The endings found so far are kept (they are the visitor's collection, as with "Start over").
- A shared, local demo is unchanged: a presenter's story survives a reload. `?resume` in the address opts out on a public link.

**Status: decided by the person (2026-12-08).**


---

## G-34 · What do the buttons on the last ending screen lead to, and how loud is the quick setup?

**Spec reference:** flow chart v5 (two streets, Rosa's then Walter's); the title card.

**Question:** (1) On Walter's ending, "Try another path" replayed Rosa's Thursday, so trying Walter's other paths meant playing Rosa's story again each time (the person, 2026-12-08). Restarting only Walter's street would leave no way back to Rosa's. (2) On the title card "Use the quick setup" was a button of the same size as "Start the story", and visitors skipped the setup the person wants them to walk through.

**Decisions:**
- Walter's ending screen, which is the last screen, has three ways on: "Try another path for Walter" (the main button: only his Thursday starts again at 10:00, the stage stays on his street, Rosa's story stays as it ended), "Try another path for Rosa" (as before: back to her check-in) and "Start over" (a quiet text link at the left end of the row: it is the least wanted of the three).
- Rosa's own ending screen is unchanged (Try another path, Continue).
- Walter's ending is a new ending screen every time his street is played, also when it is the same ending (its key carries the number of the run).
- The title card has one button, "Start the story". "Use the quick setup" is a small grey text link beside it: still there for a presenter, no longer an equal choice. Its words are unchanged.

**Status: decided with the person (2026-12-08).**


---

## G-35 · How large are the phones on a laptop, and what does a scrolling area look like?

**Spec reference:** the stage layout (Dana's phone on the left, the street on the right); the visual rules of the project (nothing covers the main actor, only real controls look like buttons).

**Question:** A teammate on a Windows laptop (a window of about 1600 by 755) found Dana's phone too small during setup: the whole phone was scaled down to fit the height, so 16px text was drawn at about 8px. The same teammate saw a wide grey scrollbar, and the person asked whether to hide it: a mouse user may not know the phone scrolls (the person, 2026-12-09).

**Decisions:**
- A device gets shorter before it gets smaller. When the window is too low for the whole phone at a readable size, the phone keeps a scale of up to 0.85 and its body is cut to the room there is (never below the proportions of a 660px-tall phone; `PHONE_READ`, `PHONE_SHORT`, `STAGE_SHORT` in `web/stage/stage.js`). The same rule sizes Dana's phone in the story, the pharmacist's tablet, and Rosa's and Elena's phones on the stage. A call screen is never cut: its keys sit at the bottom.
- During setup Dana's name chip is hidden (the line above and the tag on her painting already name her) and the clock bar, which is hidden then, takes no room, so her phone runs from the line above to the bottom of the window. Her painting keeps its size and moves right.
- A shorter phone scrolls more, so Dana's follow-up card brings the control of its next step into view by itself.
- No scrollbar of the operating system inside a device. With a mouse, Dana's app draws its own thin thumb that stays in view while the page is longer than the screen and can be dragged, plus a soft fade above the tab bar where more is below (`scrollCue` in `web/app/app.js`). Other scrolling areas (text threads, the tablet, the pharmacy page, sheets, ending cards) get a thin rounded bar (`web/style.css`). A real phone keeps its own scrolling.
- The page itself was 4px taller than the window (the stage stops 14px above the clock bar, the page kept 18px below it), which drew a page scrollbar beside the stage on Windows. The page now keeps 12px.
- While her phone rises in the opening it starts below the window; the page is clipped for that second, so no page scrollbar flashes.
- On a low window (about 650px) a block of the pharmacy page that the guide points at could sit below the fold: the page now brings it into view once, and the reader can still scroll away.
- Not done: dragging the page with the mouse as on a touch screen (new behaviour two days before the deadline), and a "scroll down" button (the thumb and the fade say it without a new control).

**Status: decided with the person (2026-12-09, option 2 of two shown).**

## G-36 · Where do the caption, the phones and the stage sit in the window?

Asked by the person after build 2026-12-09b (2026-12-09): the line above the stage is not read and takes the phone's height; on a wide, low window the phone hugs the left edge with a dark gap before the stage; Rosa's and Elena's phones are still small; the collapsed rail beside the stage is an empty box.

- **The caption** is in the clock bar now, in the middle of the window, at most two lines (`placeHint` in `web/stage/stage.js`). It never lies under the "Press Next event" tip: when the middle has no room it takes the room between the clock and the tip, then a smaller size. Top centre of the sky was shown as the other option and dropped: about 430px are free there, so a long sentence covers the roof, the sign or the sun. While Dana sets up, the bar is put away and the sentence stays for screen readers only.
- **Setup**: Dana's name card is back above her phone (the same card as in the story) and the sentence is gone. The phone is 26px shorter for it at 1600x755; its text keeps its size. Phone and painting are one pair with the same margin on both sides.
- **Story**: the phone (or its card) and the stage are one group in the middle; the group is as wide as its left column plus the picture at the height it has, so there are no dark bands beside the picture.
- **Rosa's and Elena's phones** come down over the relay line and stop above the clock bar (about 13px text at 1600x755, was about 10px). Cost: while such a phone is open it hides the right part of the relay line (on a 1512x900 window also the last node of Rosa's own line); the line is back when the phone closes. A face or a name on the line that the phone covers or cuts in half fades out while the phone is open (half a circle beside the phone's edge read as a mistake); the line itself runs on behind the phone. The guide's tip stays above the relay line. Walter's desk phone is unchanged (its keys and words are large already).
- **Put away**, Dana's phone and the pharmacist's tablet are a small card only as tall as what it says, not a full-height rail. Opening unfolds the device from under the card (0.4s); putting it away folds it up (0.24s) before the stage takes its room. Reduced motion: no fold.
- **The pharmacist's face** is the woman of the ending paintings (black hair in a low bun, round gold glasses, white coat, green shirt), drawn as the same cut-paper puppet as everyone else (`web/stage/people.js`), so it changes everywhere the face is used.
- **A tall window** (1512x900 with a phone open): the picture is as wide as the room beside the phone and cannot fill the height. The stage's box is now only as tall as the picture and sits in the middle of that height, so the choice card and the people's phones stay on the picture (with the caption gone from the top, the box had become taller than the picture and the choice card slid down over the relay line's titles).
- Not done: filling the collapsed column with a small phone or the last message (it would pull the eye off the stage), and dropping the column for the Dana node on the relay line (too small to read as something to press).

**Status: decided with the person (2026-12-09): caption at the bottom centre chosen from two mock-ups; the other five points agreed before the build.**

## G-37 · Why did the opening flash, and why did the painting stutter as it was lifted?

Asked by the person on the live build 2026-12-09d (2026-12-09): one or two wrong frames when HeatCare's light lands on Dana's phone in the opening, and a stutter when the painting is lifted after setup and Rosa's street comes up.

- **The flash**: when the travel ended, the class that held Rosa's painting away and the dark backdrop faded out was dropped, so both came back in full for one frame and then faded with the layer (0.3s). The layer now goes at once at the end of the travel (`endPair` in `web/stage/stage.js`, `body.pair-done` in `stage.css`). The fade stays for the path without a travel (reduced motion, quick setup).
- **The stutter**: the lifted sheet was 40 bands, each a full copy of the painting, re-cut and re-shaded every frame, with a brightness filter on every band that had turned over, while the street rises under it. What has turned right over is flat and the same for every band, so it is one piece now; 14 bands lie across the bend alone (never coarser there than before at the end of the pull), and the shade on the back is a tint in the paper, not a filter. The look is the same: checked frame by frame against the old recording (differences under one pixel at the edges).
- Measured in the cloud (software drawing, 3D loop off): about 5 frames in the 1.26s of the lift before, 8 to 11 after. Not measured: frames on a real graphics card (the cloud has none; the browser pane on the person's Mac runs at one frame a second in the background). If it still stutters there, the next step is to start the street's rise later, which changes the tuned timing and is the person's choice.

**Status: asked for and agreed by the person (2026-12-09, "fix both"); the smoothness on a real machine waits for their look.**

## G-38 · Why did the title take 5 to 10 seconds, and why did the stage drop frames on a Windows laptop?

Asked by the person on the live build 2026-12-09e (2026-12-10): the title card took 5 to 10 seconds to show, and the whole story dropped frames on a Windows laptop (a little on the Mac too).

- **The wait**: the title card was drawn only after the whole paper theatre was built (three.js downloaded and every paper piece printed). The server also sent every file uncompressed and forbade the browser to keep any of them, so each visit downloaded about 3 MB. Now the title card comes first and the theatre is built behind the curtain. "Start the story" and the quick setup wait for it. Text files go compressed. The three.js library is kept for a week. Our own files are checked again on every load: an unchanged file costs a short "not modified" answer, never a stale copy.
- **The frames**: the 3D picture was painted at up to 2 device pixels per CSS pixel (a retina Mac), with four full-screen effect passes and a shadow map, every frame, also while the curtain or Dana's setup covered it. Now it is painted at most at 1.5. It drops once to 1 if the picture cannot keep up (90 frames averaging over 26 ms; `?sharp` turns this off). It is not painted while covered, although the paper keeps moving, so every timing is the same as before.
- Measured in the cloud (CPU slowed 4x, 20 Mbit/s, software drawing): the title showed after 8.4 s, now 1.3 s. A second visit took 7.7 s and 3 MB, now 0.9 s and 15 KB. Frame rate on the title page went from 4.8 to 32, on the setup page from 20 to 40 (software drawing, so read the ratios). The street itself is unchanged at a 1.25 screen and about 30% faster at 2. Screenshots of the title, setup, street and the lift are the same as before. Not measured: a real graphics card (the cloud has none).

**Status: asked for and agreed by the person (2026-12-10, 开始, "test that it really helps first").**

## G-39 · How does HeatCare's light get from Dana's setup to Rosa?

Asked by the person (2026-12-09/10): the light is HeatCare, and during setup it is HeatCare that reads Dana's photos, so it should stay by her phone; after setup it should carry the setup to Rosa, one thing at a time, and Rosa's phone should open only once the light is beside her.

- **During setup** the light waits just outside the top-right corner of Dana's phone, with a gap, so it does not read as an unread badge (`setupCorner` in `web/stage/stage.js`). The opening's flying light now ends there and the stage's light takes over in the same place (before, it melted into the phone). While HeatCare looks through her photos and reads the labels it breathes quicker and a little larger (`.hc-orb.busy`).
- **After "Send"** (`HAND` in `stage.js`, times from the tap): the photo is lifted as before; the light leaves Dana's corner at once and glides over the sky, to the right of the heat card, then waits just above Rosa's house; Rosa's street rises under the last of the sheet (70% of the lift, was 42%), seen whole in a wide shot; the camera goes in on Rosa at 2.6s; her front wall folds down; once the wall is half down (`book.wallFold`, at about 3.9s) the light comes down and lands beside her at about 5.1s; 0.5s later (about 5.6s) her phone opens with HeatCare's text and the guide frames YES. Her phone keeps its place on the stage while hidden (`body.handing`), so the camera frames the same shot before and after it opens. A tap on the stage once the street is up skips to the end. Reduced motion: no flight, as before.
- **Caption**: while the light travels, the caption says 🆕 "HeatCare takes Dana's setup to Rosa in Mesa." (approved by the person); Rosa's line comes with her phone.
- **Lighter drawing** (from the performance review): the breathing value is set on the light, its frame and the guide tip only, not on the page's root (which restyled the whole page every frame); the two lights have no drop-shadow filter (a wider soft stop in their gradient instead); the tail's canvas is not cleared when nothing is on it.
- Not measured: the real timing and frame rate on a graphics card (the cloud draws in software; the sequence was checked step by step on a stepped clock).

**Status: asked for and agreed by the person (2026-12-10, option B and the additions).**
