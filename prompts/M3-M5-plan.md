# M3 to M5 plan, in one Bob task (decided Dec 2)

Replaces `M3-plan.md`, `M4-plan.md` and `M5-plan.md`. One task instead of three: less pasting, and no recording is needed (the organizers ask for a written summary of Bob use; recordings are optional support).

New task. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/01-escalation.md @/docs/spec/03-demo-scenario.md @/docs/spec/05-acceptance.md @/docs/spec/06-ui.md @/docs/spec/07-requirements.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md @/api/main.py @/api/routes/explain.py @/api/routes/plan.py

You are planning the last three milestones of HeatCare in one task: M3, M4 and M5.
Write three plan files: docs/plans/PLAN-M3.md, docs/plans/PLAN-M4.md and docs/plans/PLAN-M5.md. Do not write code in this task.

What already exists (built and tested, 571 tests pass). Read these files yourself where you need detail; do not restructure them:
- M0: escalation/engine.py is a pure function step(episode, event) -> (episode, actions) with the state table as data; escalation/templates.py holds the fixed texts; rules/ holds the safety check, the combination rule and the alert thresholds.
- M1: POST /api/recognize (api/routes/recognize.py) and GET /api/health. Every response carries "source": "live" or "sample".
- M2: POST /api/explain and POST /api/plan (the two route files above). The program, not the caller, works out tiers, the combination rule and the count of tier A medicines. A medicine the sample provider has no result for comes back with "checked": false and must be shown as "not checked", never as "Not listed".
- Model providers sit behind one interface in api/providers/. More providers may be added; the front end must depend only on "source".

Decisions that change the scope (Dec 2):
- The organizers confirmed that a demonstration of the working prototype in the video is sufficient. So there is NO hosting and NO deployment in M5. The app runs locally for the recording.
- The video shows the default path of the 13 steps. Plan M3 so that the default path works first, from a clean reset, before any branch.

Scope of M3 (front end and scenario engine) -> PLAN-M3.md:
- POST /api/escalation/step (a stateless wrapper around the engine) and GET /api/scenario.
- web/: one page with the caregiver app, the older adult's phone, Elena's call card, Walter's call card and the demo controls (Next, Play all with pause, Branches, Reset). Plain HTML, CSS and JavaScript, no build step.
- The 13 steps in order, calling /api/recognize, /api/explain and /api/plan at steps 2, 3 and 6, and the escalation endpoint for every check-in event in steps 7 to 11.
- The urgent alert with three buttons, and the status lines for the local contact, using the fixed texts.
- The AI status badge ("AI: live" or "AI: sample results", from "source"), the fixed safety sentence on every screen with medicine information, and a "Simulated" label on every simulated element.
- Order the sub-tasks in three groups: (A) default path of the 13 steps, (B) P1 branches, (C) P2 items. Group C is built only if time allows.

Scope of M4 (pharmacy view, simple version) -> PLAN-M4.md:
- Three counts, a progress bar, the exceptions first with their timelines, and the confirmed line with the confirmed-by breakdown.
- It reads the same episode state as the caregiver app, so the counts change with the branch.
- Tests: every row of the "counts by branch" table. No medicine lists and no assigned tasks appear anywhere in the view.
- The log-outcome control is P2: list it separately and do not plan it in detail.

Scope of M5 (end-to-end test and README) -> PLAN-M5.md:
- An automated end-to-end test that runs the 13 steps through the API and asserts the acceptance checks 1 to 16 that an API test can assert. Say which checks need a person looking at the screen.
- README.md: what HeatCare is, setup, environment variables, how to run the app, the tests and the evaluation, what is simulated, and how IBM Bob was used (point to bob-logs/LOG.md).
- A check that the repository can be made public: no key, no .env, no recording, no personal data in any tracked file.

Each plan file must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. The sub-tasks in order, each small enough to build and test on its own.
5. The exact commands to run the tests.
Put anything in the spec that is unclear or contradictory in docs/GUESSES.md, with the assumption you propose, numbered from G-26. Do not hide a guess.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec. Keep each plan as short as it can be while still complete.
```

**Then:** tell Claude "done". No recording and no Usage number are needed. Claude reviews the three plans, decides the new GUESSES entries and builds from them.
