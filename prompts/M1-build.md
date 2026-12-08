# M1 build: label reading and evaluation

**Run in Claude Code, not Bob** (decided Nov 29). Bob has already written `docs/plans/PLAN-M1.md` and Claude has reviewed it. In Claude Code, paste everything in the block:

```
@/docs/plans/PLAN-M1.md @/docs/GUESSES.md @/docs/spec/02-ai-layer.md @/docs/spec/05-acceptance.md

Implement PLAN-M1.md revision v2. Section 0 of the plan overrides the sections after it. The decisions in GUESSES.md are final.
Run the evaluation on the sample provider first, then live for both vision models named in R15, and commit both results files. If hidden_names_completed is above zero on a live run, apply R4 and run again; if it is still above zero, stop and report. Work in small steps and run the tests after each step.
Credentials are in .env. Never print, log or echo a credential.
When you finish, run the full test suite and give me a summary with:
- the files you created or changed,
- the number of tests and the result,
- every entry you added to docs/GUESSES.md,
- anything in the plan you did not finish.
Do not mark the work done while a test is failing.
```

**Done when:** the runner writes a results file and it shows **zero hidden names completed**. If it does not, stop here and tell Claude before building anything else.

**Then:** Claude Code fills in one row of `bob-logs/LOG.md` marked "Claude Code (not Bob)" and commits:

```
git add -A && git commit -m "M1 (Claude Code, from Bob plan): label reading and evaluation"
```
