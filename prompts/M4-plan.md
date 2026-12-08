# M4 plan: pharmacy view

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/03-demo-scenario.md @/docs/spec/06-ui.md @/docs/spec/07-requirements.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md

You are planning milestone M4 of HeatCare: pharmacy view.
Write the plan to docs/plans/PLAN-M4.md. Do not write code in this task.

Scope of M4:
- The pharmacy view: three counts, a progress bar, the exceptions first with their timelines, the confirmed line with the confirmed-by breakdown, and the log-outcome control (P2).
- It reads the same episode state as the caregiver app, so the counts change with the branch.
- Tests: every row of the "counts by branch" table. No medicine lists and no assigned tasks appear anywhere in the view.

The plan must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. Anything in the spec that is unclear or contradictory. Put each one in docs/GUESSES.md with the assumption you propose. Do not hide a guess.
5. The exact commands to run the tests.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec.
```

**Before you go on:** read `docs/plans/PLAN-M4.md`. If something is wrong, tell Bob in the same chat and let it fix the plan. Take a screenshot of the finished plan.
