# M0 plan: rules, guidance library, alert thresholds and the escalation engine (no model)

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/01-escalation.md @/docs/spec/02-ai-layer.md @/docs/spec/04-architecture.md @/docs/spec/05-acceptance.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md

You are planning milestone M0 of HeatCare: rules, guidance library, alert thresholds and the escalation engine (no model).
Write the plan to docs/plans/PLAN-M0.md. Do not write code in this task.

Scope of M0:
- The repository layout from the architecture spec.
- library/guidance.json with the nine entries of the guidance library.
- rules/: the safety check on generated text (every banned phrase, the fluid-limit list, the 220-character limit), the combination rule, and the alert thresholds.
- escalation/: step(episode, event) -> (episode, actions) as a pure function with no I/O. The state table is stored as data. Include the constants, the fixed message templates and the privacy check for messages to a local contact.
- Tests: one test for every row of the state table, including rows 8a, 21a, 23a and 27a; one for every guardrail G1 to G9; the privacy tests of evaluation item E10, including awkward names and deliberately leaking sentences; one for every banned phrase; the combination rule; every threshold row.
- Six scenario traces as tests: Rosa's default path; Rosa never replies and Dana does nothing; Walter never answers; Gloria T.; Rosa replies 1 before Elena's callback; a request placed at 19:55.
No model is called in M0. No web framework is needed yet.

The plan must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. Anything in the spec that is unclear or contradictory. Put each one in docs/GUESSES.md with the assumption you propose. Do not hide a guess.
5. The exact commands to run the tests.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec.
```

**Before you go on:** read `docs/plans/PLAN-M0.md`. If something is wrong, tell Bob in the same chat and let it fix the plan. Take a screenshot of the finished plan.
