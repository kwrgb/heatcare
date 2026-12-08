# M5 build: end-to-end test, README and hosting

**Run in Claude Code, not Bob** (decided Nov 29). Bob has already written `docs/plans/PLAN-M5.md` and Claude has reviewed it. In Claude Code, paste everything in the block:

```
@/docs/plans/PLAN-M5.md

Implement this plan exactly. Work in small steps and run the tests after each step.

When you finish, run the full test suite and give me a summary with:
- the files you created or changed,
- the number of tests and the result,
- every entry you added to docs/GUESSES.md,
- anything in the plan you did not finish.
Do not mark the work done while a test is failing.
```

**Done when:** the end-to-end test passes and a teammate can run the project from the README alone.

**Then:** Claude Code fills in one row of `bob-logs/LOG.md` marked "Claude Code (not Bob)" and commits:

```
git add -A && git commit -m "M5 (Claude Code, from Bob plan): end-to-end test, README and hosting"
```
