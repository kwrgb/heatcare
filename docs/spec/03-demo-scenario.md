<!-- Extracted word for word from HeatCare PRD v0.8, section 11. If this file and the PRD ever differ, the PRD wins. -->

## 11. Demo specification

### 11.1 Frozen demo path (13 steps)

The build must reproduce these steps in order. Times are simulated. Steps 9 and 10 are new in v0.8.

| # | Time | What happens | AI call | Engine rows |
|---|---|---|---|---|
| 1 | Mon 09:00 | Dana confirms she has her parent's permission and starts setup | | |
| 2 | Mon 09:00 | Six bottle photos are read. Five are named. One is partly hidden and is refused | `recognize` | |
| 3 | Mon 09:00 | Dana confirms each name and picks the refused one by hand. Medicines are matched to the guidance library | `explain` | |
| 4 | Mon 09:02 | Four questions answered; Dana names Elena as local contact; setup done. Rosa gets the opt-in text and replies YES. Elena gets hers and replies YES | | |
| 5 | Tue 06:00 | Forecast reaches Level 2. Dana gets her first alert | | |
| 6 | Thu 06:00 | Level 3, 113°F. Dana gets today's plan with three actions | `plan` | |
| 7 | Thu 10:00 | Check-in text to Rosa. First automated call to Walter, no answer | | 1 |
| 8 | Thu 10:07 | Rosa replies 2. She gets the 211 auto-reply. Dana gets an urgent alert with three buttons | | 3 |
| 9 | Thu 10:09 | **Dana taps "Ask Elena to check on her".** Elena's phone rings; she presses 1. Dana sees "Elena is going over. We'll call her back at 10:29." | | 12, 15 |
| 10 | Thu 10:29 | **HeatCare calls Elena back. She presses 1.** Dana sees "✓ Elena saw Mom at 10:29. She's OK." The alert closes | | 19 |
| 11 | Thu 12:00 | Second call to Walter, no answer | | 8a, 10 |
| 12 | Thu 12:30 | Pharmacy view: 40 enrolled, 35 confirmed, 4 no response, 1 needs help | | |
| 13 | Sun 06:00 | HeatRisk falls back to Level 2. Check-ins stop and the Level 3 plan is marked "Expired — forecast updated". Walter's episodes go into history as "Unresolved" | | 28 |

### 11.2 Branches

Priority P1 branches must work in the submitted demo. P2 branches are built if time allows; the engine covers all of them in tests either way.

**Rosa's reply (step 8)**

| Reply | System response | Priority |
|---|---|---|
| 1 | Check-in closes by itself. Dana sees a confirmation | P1 |
| 2 (default) | 211 auto-reply. Urgent alert to Dana | P1 |
| 3 | 911 auto-reply. Urgent alert to Dana | P1 |
| Anything else | Treated as needing attention. Urgent alert to Dana with the exact message | P1 |
| No reply | Automated call at 12:00. Urgent alert to Dana | P1 |

**Dana's action on the urgent alert (step 9)**

| Action | System response | Priority |
|---|---|---|
| Ask Elena to check on her (default) | Request call to Elena | P1 |
| I reached her | Alert closes, confirmed by family (the v0.7 default) | P1 |
| No action for 30 minutes | HeatCare calls Elena automatically and tells Dana | P2 |

**Elena's answers (steps 9 and 10)**

| Answer | System response | Priority |
|---|---|---|
| Request: 1, then callback: 1 (default) | Confirmed by local contact | P1 |
| Callback: 3, no answer at the door | Dana is alerted with the 911 line. Row pinned in the pharmacy view | P2 |
| Callback: 2, she needs help | Dana is alerted with the 911 line. Row pinned | P2 |
| Request: 2, or no pickup twice | Dana is told. Alert stays open | P2 |

**Walter's call:** answers and presses 1 / no answer (default). P1.

### 11.3 Scenario data

- **People:** Dana (daughter, Chicago). Rosa, 78, Mesa AZ 85201, lives alone, working AC until Thursday, doctor limits fluids to 1.5 L, reached by text. **Elena, next-door neighbor, Rosa's local backup contact, opted in.** Walter, 81, lives alone, no family nearby, landline, enrolled at the pharmacy counter, **no local contact on file**. Mesa Community Pharmacy (fictional).
- **Forecast, Mon to Sun:** HeatRisk 1, 2, 2, 3, 4, 3, 2. Highs 104, 108, 110, 113, 116, 114, 109 °F. Level names and colors: 0 Little to none (green), 1 Minor (yellow), 2 Moderate (orange), 3 Major (red), 4 Extreme (magenta). Always show the number and the word, never color alone.
- **Medicines and expected results:**

| Photo | Label reads | Expected name | Expected match |
|---|---|---|---|
| bottle-1 | LASIX 20 MG | furosemide | CDC-DIU, tier A |
| bottle-2 | LISINOPRIL 10 MG | lisinopril | CDC-ACE, raised to A by the combination rule |
| bottle-3 | Quetiapin 25mg (handwritten) | quetiapine | CDC-APS, tier A |
| bottle-4 | METFORMIN ER 500 MG | metformin | Not listed |
| bottle-5 | ATORVASTATIN 20 MG | atorvastatin | Not listed |
| bottle-6 | SER…LINE 50 MG (middle hidden) | refused; Dana picks sertraline | CDC-SSRI, tier B |

- **"3 of Mom's medicines"** in the alert counts the tier A medicines: furosemide, lisinopril (by the combination rule) and quetiapine. Sertraline is tier B; it appears on the plan card and is not counted in the push text. Four medicines match the library in total.
- **Sample plan (used only when no live call succeeds):** push text "Major heat in Mesa today, up to Level 4 on Friday. 3 of Mom's medicines need extra care." Actions: "Call Mom this evening and ask how she is feeling." / "Ask her to check that the AC is on and cooling." / "She has a fluid limit: ask her doctor how to handle fluids on hot days."

### 11.4 Pharmacy roster at Thursday 12:30, default branch

Illustrative, synthetic data; the screen says so.

| Status | Count | Detail |
|---|---|---|
| Enrolled | 40 | |
| Confirmed | 35 | Confirmed by: self 26 · family 7 · local contact 2. The two are Rosa and one enrolled person with no family on file |
| No response | 4 | Walter K., Irma C., Joe V., Lena W. |
| Needs help | 1 | Gloria T. |

Rows with a specified timeline:

| Person | Timeline |
|---|---|
| Rosa (confirmed, collapsed) | 10:00 text · 10:07 replied 2 · 10:07 auto-reply 211 · 10:07 family notified · 10:09 local contact asked · 10:29 local contact saw her |
| Walter K. (no response) | 10:00 call — no answer · 12:00 call — no answer · no family or local contact on file |
| Gloria T. (needs help) | 10:12 replied 2 · 10:12 auto-reply 211 · 10:12 local contact called — no answer · 10:22 called again — no answer · no family on file |

Irma C., Joe V. and Lena W. keep the timelines they have in the prototype (open item N3).

**Counts by branch** (Confirmed / No response / Needs help):

| Branch (everything else as in the default) | Confirmed / No response / Needs help | Confirmed by: self · family · local contact |
|---|---|---|
| Default: Rosa replies 2, Dana asks Elena, Elena saw her | 35 / 4 / 1 | 26 · 7 · 2 |
| Rosa replies 3 or something unclear, then the same follow-up | 35 / 4 / 1 | 26 · 7 · 2 |
| Dana taps "I reached her" instead of asking Elena | 35 / 4 / 1 | 26 · 8 · 1 |
| Rosa replies 1 | 35 / 4 / 1 | 27 · 7 · 1 |
| Elena reports no answer at the door, or that Rosa needs help | 34 / 4 / 2 | 26 · 7 · 1 |
| Rosa does not reply and Dana takes no action by 12:30 | 34 / 5 / 1 | 26 · 7 · 1 |
| Walter answers and presses 1 | 36 / 3 / 1 | 27 · 7 · 2 |

The view shows status and timelines only, lets the pharmacist log an outcome, assigns no tasks and shows no medicine lists.

### 11.5 Demo controls and honesty labels

- Fixed scenario "Mesa · July heat wave". Bottom bar: **Next**, **Play all** (with pause), **Branches**, **Reset**.
- Model status is always visible: `AI: live` or `AI: sample results`.
- Every simulated element (push, text, call, photo capture, forecast, roster) carries a "Simulated" label.
- Must work at 1920, 1280, 820 and 390 px wide: controls visible, the active panel in view, no horizontal overflow. (The prototype was checked at these widths; the Bob build has to be checked again.)
