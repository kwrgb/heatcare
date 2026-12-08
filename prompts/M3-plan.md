# M3 plan: front end and scenario engine

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/03-demo-scenario.md @/docs/spec/06-ui.md @/docs/spec/01-escalation.md @/docs/spec/07-requirements.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md

You are planning milestone M3 of HeatCare: front end and scenario engine.
Write the plan to docs/plans/PLAN-M3.md. Do not write code in this task.

Scope of M3:
- POST /api/escalation/step (stateless wrapper around the engine) and GET /api/scenario.
- web/: one page with the caregiver app, the older adult's phone, Elena's call card, Walter's call card and the demo controls (Next, Play all with pause, Branches, Reset).
- The 13 steps in order, calling the API at steps 2, 3 and 6 and the escalation endpoint for every check-in event in steps 7 to 11.
- All P1 branches. P2 branches only if the plan shows they are cheap.
- The urgent alert with three buttons, and the status lines for the local contact, using the fixed texts.
- The AI status badge and a "Simulated" label on every simulated element.
List P2 items separately in the plan so they can be dropped.

The plan must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. Anything in the spec that is unclear or contradictory. Put each one in docs/GUESSES.md with the assumption you propose. Do not hide a guess.
5. The exact commands to run the tests.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec.
```

**Before you go on:** read `docs/plans/PLAN-M3.md`. If something is wrong, tell Bob in the same chat and let it fix the plan. Take a screenshot of the finished plan.
