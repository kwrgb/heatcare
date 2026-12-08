# AGENTS.md — Ask mode

This file provides guidance to agents answering questions about this repository.

## Counterintuitive project facts

- **`docs/spec/` files are PRD extracts, not summaries.** They are copied word for word from the PRD. If a spec file and the PRD disagree, the PRD wins.
- **The escalation engine has no model.** Despite being in an AI healthcare app, `escalation/` is pure Python with no ML — it is a data-driven state machine. M0 is built entirely without any AI call.
- **`POST /api/escalation/step` is not in the PRD's endpoint list.** It was added in the build brief so the browser can invoke the tested engine. The original PRD endpoints are `recognize`, `explain`, `plan`, and `GET /api/health`.
- **"Sample" ≠ "cached."** `source: "sample"` means the result is a handwritten stub, never the product of a model call. It must never be presented as model output.
- **The privacy check on local-contact messages should never fire in normal operation.** Templates are fixed, so the check is a guard against future template edits leaking medical information — not a runtime filter on dynamic content.
- **Pharmacy view shows no medicine lists and assigns no tasks.** It is a status and timeline view only.
- **Walter has no family and no local contact on file.** His episodes can never reach CONFIRMED by the automated path — he will always end as "Unresolved" in the demo scenario.
- **The combination rule is a T1 (hackathon) requirement**, not an optional enhancement. Lisinopril must become tier A whenever furosemide is confirmed.
- **There are two separate daily caps:** `ELDER_DAILY_CONTACTS` = 2 (the older adult) and `BACKUP_DAILY_CALLS` = 4 (the local contact). Hitting a cap does not close the episode; it only blocks new automated calls.
- **`bob-logs/LOG.md` is hand-kept.** Bobalytics export is unavailable on the trial plan. Every row must be filled in manually right after the session, with a screenshot or recording.
- **`docs/GUESSES.md` may not exist yet** — it is created by the agent when the spec leaves a gap.
