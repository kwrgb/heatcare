# M2 build: matching and plan

**Run in Claude Code, not Bob** (decided Nov 29). Bob has already written `docs/plans/PLAN-M2.md` and Claude has reviewed it. In Claude Code, paste everything in the block:

```
@/docs/plans/PLAN-M2.md

Implement this plan exactly. Work in small steps and run the tests after each step.

When you finish, run the full test suite and give me a summary with:
- the files you created or changed,
- the number of tests and the result,
- every entry you added to docs/GUESSES.md,
- anything in the plan you did not finish.
Do not mark the work done while a test is failing.
```

**Done when:** the six scenario medicines return the expected matches and the fluid-limit plan passes the rules.

**Then:** Claude Code fills in one row of `bob-logs/LOG.md` marked "Claude Code (not Bob)" and commits:

```
git add -A && git commit -m "M2 (Claude Code, from Bob plan): matching and plan"
```
