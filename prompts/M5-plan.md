# M5 plan: end-to-end test, README and hosting

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/05-acceptance.md @/docs/spec/04-architecture.md @/docs/spec/03-demo-scenario.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md

You are planning milestone M5 of HeatCare: end-to-end test, README and hosting.
Write the plan to docs/plans/PLAN-M5.md. Do not write code in this task.

Scope of M5:
- An automated end-to-end test that runs the 13 steps through the API and asserts acceptance checks 1 to 16.
- README.md: what HeatCare is, setup, environment variables, how to run the app, the tests and the evaluation, and a clear list of what is simulated.
- A hosting plan for one small service that serves the API and the static front end. Propose two options, one of them on IBM Cloud, with the steps for each. Do not deploy in this task.

The plan must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. Anything in the spec that is unclear or contradictory. Put each one in docs/GUESSES.md with the assumption you propose. Do not hide a guess.
5. The exact commands to run the tests.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec.
```

**Before you go on:** read `docs/plans/PLAN-M5.md`. If something is wrong, tell Bob in the same chat and let it fix the plan. Take a screenshot of the finished plan.
