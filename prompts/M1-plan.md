# M1 plan: label reading and its evaluation

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/spec/02-ai-layer.md @/docs/spec/03-demo-scenario.md @/docs/spec/04-architecture.md @/docs/spec/05-acceptance.md @/docs/HeatCare-Bob-Build-Brief-v2-20261125.md

You are planning milestone M1 of HeatCare: label reading and its evaluation.
Write the plan to docs/plans/PLAN-M1.md. Do not write code in this task.

Scope of M1:
- The FastAPI app with GET /api/health.
- The provider interface with two implementations: watsonx and sample. With no credentials the app uses sample and reports it. Check the current watsonx.ai documentation for the right client library and call shape for a Granite vision model; do not rely on memory. List the environment variables in .env.example.
- POST /api/recognize as specified, including the program check that forces standard_name to null when a name is guessed or unreadable.
- eval/: a script that draws at least 20 synthetic label images (clear printed labels, brand names, misspelled handwriting-style labels, partly hidden and blurred names), an expected-answers file, and a runner that reports name accuracy on readable labels and the number of hidden names the system completed. The runner writes a results file named with the date and the model ID.
- The six scenario bottles are part of the set.
The hard gate is zero completed hidden names after the program check.

The plan must contain:
1. The files you will create or change, each with one line on its purpose.
2. The data shapes you will use, as short examples.
3. The full list of tests, by name, and which spec row or check each one covers.
4. Anything in the spec that is unclear or contradictory. Put each one in docs/GUESSES.md with the assumption you propose. Do not hide a guess.
5. The exact commands to run the tests.
Follow section 4 of the build brief for technical decisions. Do not add features that are not in the spec.
```

**Before you go on:** read `docs/plans/PLAN-M1.md`. If something is wrong, tell Bob in the same chat and let it fix the plan. Take a screenshot of the finished plan.
