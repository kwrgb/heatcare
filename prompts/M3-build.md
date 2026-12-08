# M3 build: front end and scenario engine

**Run in Claude Code, not Bob** (decided Nov 29). Bob has already written `docs/plans/PLAN-M3.md` and Claude has reviewed it. In Claude Code, paste everything in the block:

```
@/docs/plans/PLAN-M3.md

Implement this plan exactly. Work in small steps and run the tests after each step.
Use plain HTML, CSS and JavaScript with no build step. Follow the UI spec. Do not put any escalation logic in JavaScript: every state change comes from the escalation endpoint.
When you finish, run the full test suite and give me a summary with:
- the files you created or changed,
- the number of tests and the result,
- every entry you added to docs/GUESSES.md,
- anything in the plan you did not finish.
Do not mark the work done while a test is failing.
```

**Done when:** all 13 steps and all P1 branches run from a clean reset with no console errors.

**Then:** Claude Code fills in one row of `bob-logs/LOG.md` marked "Claude Code (not Bob)" and commits:

```
git add -A && git commit -m "M3 (Claude Code, from Bob plan): front end and scenario engine"
```
