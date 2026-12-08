# M2 plan: matching medicines to the library and writing the plan

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/02-ai-layer.md @/docs/spec/03-demo-scenario.md @/docs/spec/05-acceptance.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md @/api/providers/protocol.py @/api/providers/sample.py @/api/routes/recognize.py

You are planning milestone M2 of HeatCare: matching medicines to the library and writing the plan.
Write the plan to docs/plans/PLAN-M2.md. Do not write code in this task.

Scope of M2:
- POST /api/explain and POST /api/plan as specified.
- Program checks: every library ID exists or is NONE; the combination rule is applied by the program; every generated string passes the safety check; a plan has exactly three actions.
- On any failed check, return the sample result with source "sample" and log the reason.
- Tests: the six scenario medicines return the expected matches; lisinopril is raised to tier A when furosemide is present; a plan for the fluid-limit case contains no banned phrase; a deliberately bad model output is rejected and replaced.

The plan must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. Anything in the spec that is unclear or contradictory. Put each one in docs/GUESSES.md with the assumption you propose. Do not hide a guess.
5. The exact commands to run the tests.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec.

What already exists (milestone M1, built and tested, 410 tests pass):
- The provider interface in api/providers/ with two implementations, watsonx and sample, and the route POST /api/recognize in api/routes/recognize.py. Extend this interface and follow the same patterns. Do not replace or restructure M1 code.
- The watsonx provider calls the REST API with httpx. Keep that. Do not add an SDK.

Findings from M1 that the plan must handle:
- In a live test the text model (ibm/granite-4-h-small) returned an explanation of 25 words; the limit is 22. Plan a word-count check for every length limit in the spec, with exactly one retry, then the sample result.
- The watsonx.ai token quota is used up for now. Every M2 test must pass with the sample provider and with a fake provider that returns chosen text. No test may need a live call. Plan one small optional script for a live check, to be run later, and state how many calls it makes.
```

**Before you go on:** read `docs/plans/PLAN-M2.md`. If something is wrong, tell Bob in the same chat and let it fix the plan. Take a screenshot of the finished plan.
