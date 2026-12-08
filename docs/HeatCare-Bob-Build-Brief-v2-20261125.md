# HeatCare: build brief for IBM Bob (v2)

Date: November 25, 2026. Based on PRD v0.8 (not published in this repository; the sections Bob used are in `docs/spec/`). Replaces brief v1 (Nov 19).

## 1. How to use this brief

> **Division of work (decided Nov 29):** IBM Bob writes **every milestone's plan** (Plan mode) and **builds M0 completely** (escalation engine, rules, library, thresholds, tests). Claude Code implements M1–M5 from Bob's plans. This follows the organizers' Discord answers of Nov 12 and Nov 20. The `Mx-build.md` prompts for M1–M5 are therefore run in Claude Code, not Bob.

- The PRD is the product source of truth. This brief is the build plan. The files in `docs/spec/` are the PRD sections Bob needs, cut out word for word so each prompt can reference only what it uses.
- Work one milestone at a time, M0 to M5. Every milestone has two prompts in `prompts/`: a **plan** prompt (Plan mode) and a **build** prompt (Agent mode). Paste the plan prompt, read the plan Bob writes, correct it, then paste the build prompt.
- Start a **new chat** for every prompt file. Keep auto-approval on **Read** only and approve edits and commands by hand.
- After every session, fill in one row of `bob-logs/LOG.md` and save a screenshot or recording. This is the evidence for "how we used IBM Bob" and it cannot be recreated later. Bobalytics is for Enterprise plans only, so the log is kept by hand.
- Commit to git after every milestone. Bob's Rollback button depends on git.

## 2. What changed from brief v1

| Area | v1 | v2 |
|---|---|---|
| Demo path | 12 steps | 13 steps: Dana asks Elena to knock (step 9), Elena reports (step 10) |
| Escalation | A few rules in prose | A state table with 35 rows, built as a pure function with one test per row (`docs/spec/01-escalation.md`) |
| Backup contact | A text after 30 minutes | Automated call with keypad answers; one tap by the caregiver, or automatic after 30 minutes; replaces the caregiver when there is no family |
| Milestone M0 | Rules and library | Rules, library, alert thresholds **and the escalation engine**, all without a model |
| Privacy | — | Fixed templates for the local contact plus a program check, with tests |
| Pharmacy view | Three counts | Three counts plus a confirmed-by breakdown; a branch table to test against |
| Evidence | Export task histories | A hand-kept log, screenshots and recordings (no export is documented for the trial plan) |

## 3. Scope

**Build (T1):** three AI endpoints with program checks; guidance library; safety rules; alert thresholds; the escalation engine; the 13-step scenario with its P1 branches; caregiver app; Elena's call card; pharmacy view; evaluation runner; tests.

**Simulate and label "Simulated" (T2):** push alerts, texts, voice calls, photo capture, the fixed forecast, the pharmacy roster.

**Do not build:** real SMS or calls, a live weather feed, a pharmacy-system connection, accounts or login, stored personal data, any medical advice, the pharmacist question list (AI-4), reply options beyond 1, 2 and 3.

## 4. Technical decisions for the build

These are fixed so Bob does not spend a plan re-deciding them. Bob may propose a change in a plan; a person decides.

| Topic | Decision |
|---|---|
| Language and framework | Python 3.11 or later, FastAPI, pytest |
| Front end | Plain HTML, CSS and JavaScript with no build step, served as static files by the same FastAPI app |
| Layout | As in `docs/spec/04-architecture.md` |
| Escalation engine | A Python package with no I/O. `step(episode, event)` returns `(episode, actions)`. The state table is data, not nested `if` statements |
| Engine endpoint | `POST /api/escalation/step`, stateless: it takes an episode and an event and returns the new episode and the actions. **This endpoint is an addition to the PRD's endpoint list**, needed so the browser can use the tested engine |
| Scenario data | `GET /api/scenario` returns the fixed people, forecast, medicines, roster and templates |
| AI endpoints | `POST /api/recognize`, `POST /api/explain`, `POST /api/plan`, `GET /api/health` |
| Providers | One interface, two implementations: `watsonx` and `sample`. With no credentials the app runs on `sample` and says so |
| Honest status | Every AI response carries `"source": "live"` or `"source": "sample"`. The page always shows `AI: live` or `AI: sample results` |
| Secrets | Read from environment variables. A `.env.example` lists the names. `.env` is never committed |
| Guesses | When the spec does not answer something, Bob writes the question and its assumption in `docs/GUESSES.md` instead of deciding silently |

## 5. Milestones

Each prompt file starts with the mode to use and the spec files to attach with @-mentions.

| # | Milestone | Prompt files | Done when |
|---|---|---|---|
| Setup | Project notes and rules | `prompts/00-setup.md` | `AGENTS.md` exists and contains the project rules |
| M0 | Rules, library, thresholds and the escalation engine. No model | `M0-plan.md`, `M0-build.md` | `pytest` is green; every table row, every guardrail G1–G9 and the privacy tests have a test; no model was called |
| M1 | Label reading and its evaluation | `M1-plan.md`, `M1-build.md` | The evaluation runner writes a results file. **Hard gate: zero hidden names completed** |
| M2 | Matching and today's plan | `M2-plan.md`, `M2-build.md` | The six scenario medicines return the expected matches; the fluid-limit plan passes the rules |
| M3 | Front end and scenario engine | `M3-plan.md`, `M3-build.md` | All 13 steps and all P1 branches run from a clean reset |
| M4 | Pharmacy view | `M4-plan.md`, `M4-build.md` | The default branch shows 35 / 4 / 1 with self 26, family 7, local contact 2, and every row of the branch table holds |
| M5 | End-to-end test, README, hosting | `M5-plan.md`, `M5-build.md` | The end-to-end test passes and a teammate can run the project from the README alone |

### Schedule

| Date | Work |
|---|---|
| Wed Nov 25 | Setup; M0 plan |
| Thu Nov 26 – Fri Nov 27 | M0 build |
| Sat Nov 28 – Mon Nov 30 | M1 and the gate |
| Tue Dec 1 | M2 |
| Wed Dec 2 – Thu Dec 3 | M3 |
| Fri Dec 4 | M4 and M5; hosted demo up |
| Sat Dec 5 | Build freeze |

### Cut lines

- If the M1 gate still fails on Nov 30, try another vision model for one day. If it still fails, limit `recognize` to printed labels and typed text, keep abstention, and say so in the submission.
- If M3 is not done on Dec 3, drop the P2 branches, the log-outcome control and the four-width layout check.
- If Bobcoins run short in M3, give Bob the prototype's front end as a starting point instead of asking for a new one.
- Hosting is optional. If M4 or M5 slips, skip the hosted demo and publish only a public repository.
- Never cut: the escalation tests, the M1 gate, the live/sample label, the "Simulated" labels.

## 6. Acceptance checks

The full list is in `docs/spec/05-acceptance.md` (16 checks and evaluation items E1–E10). The end-to-end test in M5 asserts checks 1–16.

## 7. Evidence to keep

One row in `bob-logs/LOG.md` per Bob session, plus:

- A screenshot of each plan Bob wrote and of each green test run.
- Two or three screen recordings of Bob at work. One should show Bob fixing a failing test; an escalation-table test in M0 is the best candidate.
- The running totals at the bottom of the log: sessions, prompts, files Bob created, tests passing.
- Each evaluation results file, committed with the date and the model ID in its name.
- One line per milestone on what the team learned about working with Bob.
- After each milestone, a screenshot of Bob's task history panel.
- The project page needs a high-level written summary of how Bob was used. `bob-logs/LOG.md` is its source.

## 8. Open decisions

| # | Decision | Default | Needed by |
|---|---|---|---|
| D1 | Runtime model and access | IBM Granite on watsonx.ai: a Granite Vision model for `recognize`, a Granite instruct model for `explain` and `plan`. Confirm the model IDs in the current catalog and that the team's account can call them. The organizers allow any model if this fails | Before M1 |
| D2 | Prototype code | Not carried over. Bob writes the code from the spec. The prototype is a visual reference for M3 | Before M3 |
| D3 | Hosting | Decide in M5 | Dec 4 |

## 9. Files in this kit

```
docs/HeatCare-Bob-Build-Brief-v2-20261125.md             this file
docs/PROJECT-RULES.md                                    standing rules for Bob
docs/spec/01-escalation.md      PRD §8   state table, guardrails, templates, privacy check
docs/spec/02-ai-layer.md        PRD §9–10  AI contracts, library, safety check, thresholds, tiers
docs/spec/03-demo-scenario.md   PRD §11  13 steps, branches, data, pharmacy roster
docs/spec/04-architecture.md    PRD §14  layout and deployment
docs/spec/05-acceptance.md      PRD §15  evaluation and acceptance checks
docs/spec/06-ui.md              PRD §13  interface rules
docs/spec/07-requirements.md    PRD §12  requirement list with tiers
prompts/                        one plan prompt and one build prompt per milestone
bob-logs/LOG.md                 evidence log
```
