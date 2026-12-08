# HeatCare project rules

These rules apply to every task in this repository.

1. The files in `docs/spec/` are the specification. Build exactly what they say. Do not add features.
2. When the spec does not answer a question, do not decide silently. Add the question and your assumption to `docs/GUESSES.md` and say so in your summary.
3. Every change comes with tests. Run `pytest` before you say a task is done, and report the result.
4. The escalation engine is a pure function with no I/O. Its state table is data. Never replace the table with hand-written branches.
5. No path may end in CONFIRMED without a person: the older adult, the family caregiver, the local contact or the pharmacist.
6. Every message to an older adult or a local contact is a fixed template from `docs/spec/01-escalation.md`. Never generate or reword them. Any change to a template re-runs the privacy tests.
7. A partly hidden or unreadable medicine name is never completed by the system.
8. Every AI call goes through the provider interface. Every AI response carries `source: live` or `source: sample`. A sample result is never labeled live.
9. Generated text must pass the safety check in `docs/spec/02-ai-layer.md` or be replaced by the labeled sample.
10. All people, medicines, rosters and weather are synthetic. Store no real personal data.
11. Secrets come from environment variables. Never write a key into a file that is committed.
12. Everything simulated in the interface carries a "Simulated" label.
13. HeatCare gives no dosing, stop or start advice, and never contacts emergency services.
