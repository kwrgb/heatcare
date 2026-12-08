# PLAN-M4 — Pharmacy view

**Milestone:** M4 · **Spec:** `docs/spec/03-demo-scenario.md` §11.3–11.4; `docs/spec/05-acceptance.md` §15.2 AC8, AC16; `docs/spec/07-requirements.md` FR-P1–P6.

**Done when:** `pytest` is green; the default branch shows 35 / 4 / 1 with self 26, family 7, local contact 2; every row of the §11.4 branch table holds.

---

## 0. What already exists and must not change

| Item | Location | Note |
|---|---|---|
| Scenario data | `scenario/data.py` (created in M3) | Roster and counts live here — no duplicate data |
| `GET /api/scenario` | `api/routes/scenario.py` | The pharmacy view reads from this endpoint |
| Episode state | Browser `window.SCENARIO_STATE.rosaEpisode` | Counts change with the branch; pharmacy view reads this |
| All existing tests | `tests/` | All must continue passing |

---

## 1. Files to create or change

| File | Action | Purpose |
|---|---|---|
| `web/panels/pharmacy.js` | create | Pharmacy view panel: three counts, progress bar, exceptions first with timelines, confirmed line |
| `web/index.html` | change | Add the pharmacy panel slot and a "Pharmacy" tab in the demo controls |
| `web/style.css` | change | Pharmacy panel: exception-row color (red left border), confirmed row collapsed style |
| `scenario/data.py` | change | Add the per-branch count table as a Python dict (all 7 rows of §11.4) |
| `api/routes/scenario.py` | change | Expose the branch table under `roster.branches` in the response |
| `tests/test_pharmacy.py` | create | All pharmacy tests (see §3) |
| `docs/plans/PLAN-M4.md` | create | This file |

---

## 2. Data shapes

### 2.1 Pharmacy view input (read from `window.SCENARIO`)

The pharmacy view needs two things:
1. The base roster from `SCENARIO.roster` (names, timelines, confirmed-by breakdown for the default branch).
2. The current episode for Rosa from `window.SCENARIO_STATE.rosaEpisode` to know Rosa's `closed_by` and `state`.

The view derives the actual counts on-the-fly by applying the branch override to the base roster:

```json
{
  "roster": {
    "enrolled": 40,
    "confirmed": 35,
    "no_response": 4,
    "needs_help": 1,
    "confirmed_by": {"self": 26, "family": 7, "local_contact": 2, "pharmacist": 0},
    "rows": [
      {"name": "Rosa", "status": "confirmed", "closed_by": "local_contact",
       "timeline": ["10:00 text", "10:07 replied 2", "10:09 local contact asked", "10:29 local contact saw her"]},
      {"name": "Walter K.", "status": "no_response", "closed_by": null,
       "timeline": ["10:00 call — no answer", "12:00 call — no answer", "no family or local contact on file"]},
      {"name": "Gloria T.", "status": "needs_help", "closed_by": null,
       "timeline": ["10:12 replied 2", "10:12 auto-reply 211", "10:12 local contact called — no answer", "10:22 called again — no answer", "no family on file"]}
    ],
    "branches": {
      "default":                     {"confirmed": 35, "no_response": 4, "needs_help": 1, "confirmed_by": {"self": 26, "family": 7, "local_contact": 2}},
      "reply_3_or_unclear_elena_saw":{"confirmed": 35, "no_response": 4, "needs_help": 1, "confirmed_by": {"self": 26, "family": 7, "local_contact": 2}},
      "dana_tap_reached":            {"confirmed": 35, "no_response": 4, "needs_help": 1, "confirmed_by": {"self": 26, "family": 8, "local_contact": 1}},
      "reply_1":                     {"confirmed": 35, "no_response": 4, "needs_help": 1, "confirmed_by": {"self": 27, "family": 7, "local_contact": 1}},
      "elena_no_answer_or_needs_help":{"confirmed": 34, "no_response": 4, "needs_help": 2, "confirmed_by": {"self": 26, "family": 7, "local_contact": 1}},
      "rosa_no_reply_dana_no_action":{"confirmed": 34, "no_response": 5, "needs_help": 1, "confirmed_by": {"self": 26, "family": 7, "local_contact": 1}},
      "walter_presses_1":            {"confirmed": 36, "no_response": 3, "needs_help": 1, "confirmed_by": {"self": 27, "family": 7, "local_contact": 2}}
    }
  }
}
```

### 2.2 Branch key derivation (computed by the browser, not sent to the server)

The browser maps the current episode state to a branch key:

```
rosaEpisode.closed_by == "local_contact"  AND  walterEpisode.state == "NEEDS_PERSON"  → "default"
rosaEpisode.closed_by == "family"  (primary_tap_reached)                               → "dana_tap_reached"
rosaEpisode.closed_by == "self"                                                        → "reply_1"
rosaEpisode.state in ("NEEDS_PERSON") AND reason in ("backup_says_help","door_no_answer") → "elena_no_answer_or_needs_help"
rosaEpisode.state in ("BACKUP_CALLING","NEEDS_PERSON") AND reason == "no_reply"        → "rosa_no_reply_dana_no_action"
walterEpisode.closed_by == "self"                                                      → "walter_presses_1"
(any state match for reply 2 or 3 that resolved via local_contact)                     → "default"
```

Default if no match.

---

## 3. Full test list

### `tests/test_pharmacy.py`

**Counts by branch (one test per §11.4 row):**

| Test name | Branch | Expected confirmed/no_response/needs_help | Expected confirmed_by |
|---|---|---|---|
| `test_branch_default` | Default | 35 / 4 / 1 | self 26, family 7, local_contact 2 |
| `test_branch_reply_3_or_unclear` | Reply 3 or unclear, Elena saw her | 35 / 4 / 1 | self 26, family 7, local_contact 2 |
| `test_branch_dana_tap_reached` | Dana taps "I reached her" | 35 / 4 / 1 | self 26, family 8, local_contact 1 |
| `test_branch_reply_1` | Rosa replies 1 | 35 / 4 / 1 | self 27, family 7, local_contact 1 |
| `test_branch_elena_problem` | Elena: no answer or needs help | 34 / 4 / 2 | self 26, family 7, local_contact 1 |
| `test_branch_rosa_no_reply` | Rosa does not reply, Dana takes no action | 34 / 5 / 1 | self 26, family 7, local_contact 1 |
| `test_branch_walter_presses_1` | Walter answers and presses 1 | 36 / 3 / 1 | self 27, family 7, local_contact 2 |

**View layout (server-side data assertions; run via pytest HTTP client):**

| Test name | Covers |
|---|---|
| `test_scenario_roster_no_medicine_list` | Roster rows in `GET /api/scenario` have no medicine-name fields | FR-P5, AC8 |
| `test_scenario_roster_no_tasks` | Roster rows have no assigned-task fields | FR-P5, AC8 |
| `test_roster_exceptions_first` | In the default branch response, non-confirmed rows precede confirmed rows | FR-P2 |
| `test_confirmed_line_breakdown` | confirmed_by totals equal confirmed count | FR-P3, AC16 |
| `test_progress_bar_data` | confirmed/enrolled = 35/40 in default branch | FR-P1, AC8 |
| `test_total_enrolled_matches_sum` | confirmed + no_response + needs_help = 40 (all 7 branches) | FR-P1 |

---

## 4. Sub-tasks

### P4a. Branch table in scenario data
**Intent:** Add the 7-row branch table to `scenario/data.py` and expose it via `GET /api/scenario`. This is data, not logic.
**Outcomes:** `GET /api/scenario` response contains `roster.branches` with all 7 branch keys and the correct counts for each.
**Steps:**
1. Add the `branches` dict (from §2.1 above) to the roster section of `scenario/data.py`.
2. Confirm it is included in the `GET /api/scenario` response (no route change needed if `scenario_route.py` serializes the whole dict).
3. Write the 7 `test_branch_*` tests and the 6 layout tests in `tests/test_pharmacy.py`.
4. Run `pytest tests/test_pharmacy.py` — all 13 tests pass.
**Files:** `scenario/data.py`, `tests/test_pharmacy.py`
**Status:** [ ] pending

---

### P4b. Pharmacy view panel
**Intent:** Render the pharmacy panel in `web/panels/pharmacy.js` using data from `GET /api/scenario` and the current episode state.
**Outcomes:** The panel shows: (1) enrolled count, confirmed count, no-response count, needs-help count, and a filled progress bar; (2) exception rows first (no-response and needs-help), each with its timeline, sorted by urgency (needs_help before no_response); (3) the confirmed line collapsed to one line showing "35 confirmed · self 26 · family 7 · local contact 2". No medicine names. No assigned tasks.
**Steps:**
1. Create `web/panels/pharmacy.js` exporting `init()` and `render(scenario, rosaEpisode, walterEpisode)`.
2. `render()` picks the branch key from the episode states (§2.2 derivation), looks up `scenario.roster.branches[key]`, and fills in the counts.
3. Build the exception rows first. Each row shows: person name, status badge (red "Needs help" or amber "No response"), timeline as a vertical list of small chips.
4. Build the confirmed row as a single collapsed line. The confirmed-by breakdown renders inline (self / family / local contact numbers).
5. Add the pharmacy panel to `web/index.html` and its tab to the controls bar.
6. Add `web/style.css` rules: red left-border on `needs_help` rows, amber on `no_response` rows, gray on confirmed.
7. Manually verify: (a) the panel shows 35 / 4 / 1 in the default branch, (b) switching to the "Dana taps I reached her" branch updates the counts to 35 / 4 / 1 · family 8 · local contact 1, (c) no medicine names appear anywhere.
**Files:** `web/panels/pharmacy.js`, `web/index.html`, `web/style.css`
**Status:** [ ] pending

---

### P4c. P2 — log outcome control (list only; do not plan in detail)
**Intent:** FR-P4: a pharmacist can log an outcome with four options, time and initials.
**Note:** This is P2. Do not build unless M3 and the branch-table tests are complete with time to spare. When built, it fires a `pharmacist_log` event to `POST /api/escalation/step` and the returned episode updates the pharmacy counts.
**Status:** [ ] pending (P2)

---

## 5. Test commands

```bash
# Run only new M4 tests
pytest tests/test_pharmacy.py -v

# Run full suite
pytest
```

---

## 6. Notes

- The pharmacy view has no server-side rendering. All logic lives in `web/panels/pharmacy.js` and `scenario/data.py`.
- The branch key derivation (§2.2) is pure JS; it has no test of its own. The 7 `test_branch_*` tests assert the data in `scenario/data.py`; the browser logic is verified manually during video recording.
- The confirmed-by numbers must sum to the confirmed count in every branch. `test_confirmed_line_breakdown` asserts this for the default branch; `test_total_enrolled_matches_sum` asserts the total for all branches.

---

## Result (Dec 2) — built together with M3 by Claude, not by Bob

The simple version is built: `POST /api/pharmacy/roster` (in `api/routes/scenario.py`, logic in `scenario/data.py`) and the pharmacy view in `web/panels.js`. Three counts and the enrolled total, a progress bar, the exceptions first with their timelines, the confirmed line with the confirmed-by breakdown. Rosa's and Walter's rows and all counts come from the same two episodes the caregiver app uses.

Tests (in `tests/test_scenario_steps.py`): every row of the counts-by-branch table (9 branches), the timelines of §11.4 word for word, exceptions first, no medicine name and no assigned task anywhere in the view, and an unclear reply is never copied into it.

Not built: the log-outcome control (P2).

