# Setup (do once)

**Step A.** In the Bob chat, type `/init` and send it. Approve the todo and edit requests. Bob creates `AGENTS.md` in the project root and rule files in `.bob/`.

**Step B.** New chat. Mode: **Agent**. Paste:

```
Read @/docs/PROJECT-RULES.md and add its 13 rules, word for word, to the root AGENTS.md under a heading "Project rules". Also add this line under "Where things are": "The specification is in docs/spec/. The build plan is docs/HeatCare-Bob-Build-Brief-v2-20261125.md."
Change nothing else. Show me the diff.
```

**Done when:** `AGENTS.md` contains the 13 rules.
