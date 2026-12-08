> **Already applied by Claude on 2026-11-29. Do not paste this into Bob.** Kept as a record of the review.

# M0 plan fixes (answers to GUESSES G-01 to G-08, plus plan corrections)

New chat. Mode: **Plan**. Paste everything in the block:

```
@/docs/plans/PLAN-M0.md @/docs/GUESSES.md @/docs/spec/01-escalation.md @/AGENTS.md

A person has reviewed PLAN-M0.md and GUESSES.md. Apply the decisions below.
Update docs/plans/PLAN-M0.md and docs/GUESSES.md, and fix the one line in AGENTS.md named in A1.
In GUESSES.md, mark each entry "Decided:" with the decision. Do not write code.
When done, list every change you made.

A. Answers to GUESSES

A1 (G-01) Decided: 35 rows. In AGENTS.md, change "§8.3, 31 rows" to "§8.3, 35 rows (1–31 plus 8a, 21a, 23a, 27a)".
A2 (G-02) Decided: approved as written. Also assert that row 23a does NOT cancel Elena's pending callback: she still checks on Rosa.
A3 (G-03) Decided: approved.
A4 (G-04) Decided, with a correction. Delete the sentence about a timer at 20:25 being a call-window event. When Dana taps "Ask" at 19:55 the episode leaves PRIMARY_ALERTED, so the 30-minute timer event that arrives later finds no matching row and does nothing (G1). Add that assertion to the 19:55 trace. Use one consistent time line: Rosa replies 2 at 19:50, Dana taps Ask at 19:55, Elena presses 1 at 19:56, window closes at 20:00 (row 27a, unchanged), callback at 20:16, Elena presses 1, CONFIRMED by local contact.
A5 (G-05) Decided: approved.
A6 (G-06) Decided: approved, with whole-word matching for every class term, so "ARB" does not match inside another word. Load the terms from guidance.json in the code, not only in the tests.
A7 (G-07) Decided: one episode, three step() calls. But event names must not encode conditions. Use generic event names, for example "checkin_due", "retry_due", "elder_call_unanswered". Whether there is a primary or a local contact comes from the episode, never from the event name. Apply this to every event name in the plan.
A8 (G-08) Decided: approved. At 12:30 the state is BACKUP_CALLING with reason no_reply, which the pharmacy view shows as "No response" (matches the 34 / 5 / 1 branch).

B. Corrections to the plan

B1 The CDC URL in the guidance.json example is wrong. The only correct URL is:
https://www.cdc.gov/heat-health/hcp/clinical-guidance/heat-and-medications-guidance-for-clinicians.html
Use it for all nine entries.
B2 Templates must not hard-code Rosa, Dana, Elena or Walter. Store them with placeholders ({elder}, {primary}, {contact}, {pronoun}, {possessive}, {time}) and render from the episode. Add the "no primary contact" variants as separate stored strings (the spec says the phrases about letting the primary know are left out), not by string surgery at run time. Render the tests for Rosa (family on file) and Walter (no family).
B3 The episode needs a field for the names and pronoun used in templates, and a field "local_contact_asked" (true once any request call to the local contact has been placed, by tap or automatically).
B4 Rows 23, 24 and 25: add the "closing text" action to the local contact when local_contact_asked is true, and test both cases (asked and not asked).
B5 Add tests for the clarification "when a guardrail blocks a call to the local contact in rows 6, 9 or 13, the engine places no call, moves to NEEDS_PERSON and tells the primary if there is one": one test each for row 6 blocked, row 9 blocked, row 13 blocked.
B6 Add a test that "Ask" is refused (no matching row, no action) when the local contact has not opted in, when it is outside the call window, when the daily cap is reached, and when the local contact was already asked once in this episode.
B7 When no row matches (G1), still append the event to the timeline, with a note "no matching row", so the timeline is complete (acceptance check 15). Return no actions.
B8 Use 2026-07-09 (a Thursday) as the scenario date in all examples and fixtures.
B9 Update the test counts in the plan after these additions.
```

**Then:** tell Claude "fixes done". Claude will re-check the updated plan before you start M0 build.
