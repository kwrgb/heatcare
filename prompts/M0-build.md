# M0 build: rules, library, thresholds and escalation engine

New chat. Mode: **Agent**. Paste everything in the block:

```
@/docs/plans/PLAN-M0.md

Implement this plan exactly. Work in small steps and run the tests after each step.
A virtual environment already exists at .venv with pytest installed. Run the tests with `.venv/bin/python -m pytest`. Do not install packages globally.
If a test fails, fix the code, not the test, unless the test contradicts the spec. If the spec itself looks wrong, stop and tell me.
When you finish, run the full test suite and give me a summary with:
- the files you created or changed,
- the number of tests and the result,
- every entry you added to docs/GUESSES.md,
- anything in the plan you did not finish.
Do not mark the work done while a test is failing.
```

**Done when:** `pytest` is green, there is a test for every state-table row and every guardrail, and no model was called.

**Then:** fill in one row of `bob-logs/LOG.md`, and commit:

```
git add -A && git commit -m "M0: rules, library, thresholds and escalation engine"
```
