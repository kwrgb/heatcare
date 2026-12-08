# M4 build: pharmacy view

**Run in Claude Code, not Bob** (decided Nov 29). Bob has already written `docs/plans/PLAN-M4.md` and Claude has reviewed it. In Claude Code, paste everything in the block:

```
@/docs/plans/PLAN-M4.md

Implement this plan exactly. Work in small steps and run the tests after each step.

When you finish, run the full test suite and give me a summary with:
- the files you created or changed,
- the number of tests and the result,
- every entry you added to docs/GUESSES.md,
- anything in the plan you did not finish.
Do not mark the work done while a test is failing.
```

**Done when:** the default branch shows 35 / 4 / 1 with self 26, family 7, local contact 2, and every row of the branch table passes.

**Then:** Claude Code fills in one row of `bob-logs/LOG.md` marked "Claude Code (not Bob)" and commits:

```
git add -A && git commit -m "M4 (Claude Code, from Bob plan): pharmacy view"
```
