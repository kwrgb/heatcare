<!-- Extracted word for word from HeatCare PRD v0.8, section 12. If this file and the PRD ever differ, the PRD wins. -->

## 12. Functional requirements

Tier is defined in §6. Priority: P1 is required for submission; P2 is built if time allows. "AC" refers to the acceptance checks in §15.2.

| ID | Requirement | Tier | Pri | Check |
|---|---|---|---|---|
| **Setup** | | | | |
| FR-S1 | Caregiver confirms they have the parent's permission before setup starts | T1 | P1 | AC1 |
| FR-S2 | Caregiver enters parent details, contact channel, one optional local backup contact and an optional pharmacy | T1 | P1 | AC1 |
| FR-S3 | The parent's check-ins start only after the parent replies YES to the opt-in text | T2 | P1 | AC1 |
| FR-S4 | The local contact is active only after replying YES; until then no ask button and no automatic call | T1 logic, T2 message | P1 | AC13 |
| FR-S5 | Four situation questions are stored and passed to `plan` | T1 | P1 | AC3 |
| FR-S6 | Language entry: English complete; Español and 中文 shown as "coming soon" | T1 | P2 | — |
| **Medicines and AI** | | | | |
| FR-A1 | `recognize` returns one object per label in the §9.1 shape | T1 | P1 | E1 |
| FR-A2 | A partly hidden or unreadable name is refused and never completed | T1 | P1 | AC2, E8 |
| FR-A3 | The caregiver confirms or corrects every medicine before it is used | T1 | P1 | AC2 |
| FR-A4 | `explain` returns a library ID or NONE; every explanation shows the ID and a CDC link | T1 | P1 | AC4, E2 |
| FR-A5 | The combination rule is applied by the program | T1 | P1 | AC5 |
| FR-A6 | A medicine with no library entry shows "Not listed… doesn't mean it's safe" | T1 | P1 | AC4 |
| FR-A7 | `plan` returns one push sentence and exactly three actions that reflect the situation answers | T1 | P1 | AC3 |
| FR-A8 | Every generated string passes the §9.4 safety check or is replaced by the labeled sample | T1 | P1 | AC3, E5 |
| FR-A9 | The fixed safety sentence appears on every screen with medicine information | T1 | P1 | AC3 |
| FR-A10 | The interface always shows `AI: live` or `AI: sample results` and never labels a sample as live | T1 | P1 | AC9 |
| **Alerts** | | | | |
| FR-H1 | Alerts follow the thresholds in §10.1 | T1 | P1 | E7 |
| FR-H2 | A first alert is sent when heat builds (Level 2) and a second when it reaches Level 3 | T1 logic, T2 push | P1 | AC1 |
| FR-H3 | A plan expires when the forecast eases and is marked as such | T1 | P1 | AC1 |
| **Check-in and escalation** | | | | |
| FR-E1 | The older adult is contacted at 10:00 by their chosen channel | T1 logic, T2 message | P1 | E9 |
| FR-E2 | Replies 1, 2, 3 and anything else are handled as in rows 2–7 | T1 | P1 | AC6, E9 |
| FR-E3 | Reply 2 or 3 always triggers the 211 or 911 auto-reply at once | T1 logic, T2 message | P1 | E9 |
| FR-E4 | At 12:00 with no reply: one automated call, and an urgent alert if there is a primary contact | T1 logic, T2 call | P1 | E9 |
| FR-E5 | The urgent alert offers: Call Mom · Ask [local contact] to check on her · I reached her | T1 | P1 | AC11 |
| FR-E6 | One tap places the request call to the local contact | T1 logic, T2 call | P1 | AC11 |
| FR-E7 | After 30 minutes with no caregiver action, the local contact is called automatically | T1 logic; demo branch | P1 logic, P2 branch | E9 |
| FR-E8 | With no primary contact, the local contact takes the caregiver's place | T1 logic; shown in roster data | P1 | E9 |
| FR-E9 | The local contact flow is two calls: request, then a callback 20 minutes after they agree | T1 logic, T2 call | P1 | AC11 |
| FR-E10 | No timer, retry limit or day boundary marks anyone OK; only a person closes an episode | T1 | P1 | AC7, AC12 |
| FR-E11 | Call window 08:00–20:00 (G3) and daily caps (G4) are enforced; neither ever closes an episode | T1 | P1 | AC14 |
| FR-E12 | Everything sent to a local contact comes from §8.5 and passes the §8.6 privacy check | T1 | P1 | AC13, E10 |
| FR-E13 | Every event and action is written to the episode timeline | T1 | P1 | AC15 |
| FR-E14 | Delivering the same event twice produces no new action | T1 | P2 | E9 |
| **Pharmacy view** | | | | |
| FR-P1 | Three counts and a progress bar for the day | T1 | P1 | AC8 |
| FR-P2 | Exceptions first, sorted by urgency, each with a timeline | T1 | P1 | AC8 |
| FR-P3 | Confirmed people collapse to one line with a confirmed-by breakdown | T1 | P1 | AC16 |
| FR-P4 | Log outcome with four options, time and initials | T1 | P2 | AC8 |
| FR-P5 | No medicine lists and no assigned tasks | T1 | P1 | AC8 |
| FR-P6 | The view reads the same episode state as the caregiver app, so counts change with the branch | T1 | P1 | AC16 |
| **Demo** | | | | |
| FR-D1 | The 13 steps run in order with Next, Play all and Reset | T1 | P1 | AC1 |
| FR-D2 | P1 branches in §11.2 are selectable | T1 | P1 | AC1 |
| FR-D3 | Every simulated element is labeled "Simulated" | T1 | P1 | AC9 |
| FR-D4 | Layout works at the four widths in §11.5 | T1 | P2 | — |
