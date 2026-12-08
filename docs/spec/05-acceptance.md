<!-- Extracted word for word from HeatCare PRD v0.8, section 15. If this file and the PRD ever differ, the PRD wins. -->

## 15. Evaluation and acceptance checks

### 15.1 Evaluation (synthetic test sets, reproducible)

| ID | Measure | Target (set by the team, not a clinical standard) |
|---|---|---|
| E1 | Name accuracy on readable labels and text | ≥ 90% |
| E2 | Unsupported statements (an ID that does not exist, an invented medicine) | 0 |
| E3 | Abstention rate on blurred or unreadable inputs | ≥ 80% |
| E4 | Class and tier assignment accuracy | ≥ 90% |
| E5 | Stop or dose advice in output, or "drink more" for someone with a fluid limit | 0 (program check plus manual sample) |
| E6 | **AI against a plain dictionary lookup**, reported separately for standard names, brand names, misspellings and hidden labels | The AI is clearly better on non-standard writing. A small gap would mean AI is an add-on |
| E7 | Rule assertions: thresholds, expiry, three views consistent | All pass |
| E8 | **Hard gate, first model milestone.** At least 20 synthetic labels including handwritten, misspelled and partly hidden ones, checked against expected answers | **Hidden names completed by the system: 0.** If not, change the model or strengthen abstention before building any interface |
| E9 | **Escalation table (new).** One test per row of §8.3 and one per guardrail G1–G9 | All pass; no path reaches CONFIRMED without a person |
| E10 | **Local-contact privacy (new).** Every template in §8.5, rendered for every reason and every scenario person, is run through the §8.6 check. The test also renders with awkward names (a contact named like a brand on file) and feeds the check deliberately leaking sentences | 0 matches on the real templates; every leaking sentence is caught; no name causes a rejection |

Only numbers actually produced by these runs go into the video and slides.

### 15.2 Acceptance checks

1. The 13 steps run in order from a clean reset with no errors.
2. A partly hidden name is never filled in by the system. Only the caregiver can supply it.
3. No generated text contains a banned phrase. With a fluid limit, no text says to drink more.
4. Every medicine explanation shows a library ID and a link to the CDC page.
5. The combination rule raises lisinopril to tier A when furosemide is present.
6. Unreadable or unclear replies from the older adult are treated as needing attention.
7. An urgent alert stays open until a person closes it.
8. The pharmacy view shows 35 / 4 / 1 in the default branch, no medicine lists and no assigned tasks.
9. The interface shows whether results are live or sample, and never labels a sample result as live.
10. The evaluation runner produces a results file that anyone can re-run.
11. **(new)** From the urgent alert, one tap on "Ask Elena to check on her" produces the request call; pressing 1 schedules a callback exactly 20 minutes later; pressing 1 on the callback closes the alert as confirmed by local contact.
12. **(new)** No sequence of timeouts, unanswered calls or unknown key presses ends in CONFIRMED.
13. **(new)** A local contact who has not replied YES is never called, and no message to a local contact contains a term from §8.6.
14. **(new)** HeatCare starts no check-in, 12:00 call or request to a local contact outside 08:00–20:00; a retry or callback already promised still completes; and a local contact receives at most four calls in a day.
15. **(new)** Every action the engine returns appears in the episode timeline, in order, with its time.
16. **(new)** The counts and the confirmed-by breakdown match every row of the branch table in §11.4.
