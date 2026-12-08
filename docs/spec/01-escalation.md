<!-- Extracted word for word from HeatCare PRD v0.8, section 8. If this file and the PRD ever differ, the PRD wins. -->

## 8. Check-in and escalation engine

This section is the specification for the `escalation` module. It contains no AI. Wording that asks a neighbor to act, or tells an older adult which number to call, must never vary, so every message here is a fixed template.

### 8.1 The ladder

| Level | Who | How they are reached | When |
|---|---|---|---|
| L0 | The older adult | Text, automated voice call, or in-app tap | 10:00, and one automated call at 12:00 if there is no reply |
| L1 | Primary contact (family caregiver) | Urgent alert in the app | Immediately on reply 2, 3 or unclear; at 12:00 on no reply |
| L2 | Local backup contact (neighbor) | Automated voice call, keypad answers | On the caregiver's one tap; automatically after 30 minutes with no caregiver action; immediately in place of L1 when there is no primary contact |
| L3 | Pharmacy view | A status page the pharmacist chooses to open | Always visible; exceptions pinned |
| — | Emergency services | **Never contacted by HeatCare.** People are told when to call 911. | — |

### 8.2 Episode and constants

An **episode** is one person on one alert day. It records: the person, the date, whether a primary contact exists, whether a local contact exists and has opted in, the channel, the state, the reason, who closed it, and a timeline of every event and action.

| Constant | Value |
|---|---|
| `CHECKIN_TIME` | 10:00 local time at the older adult's home |
| `RETRY_TIME` | 12:00 |
| `PRIMARY_TIMEOUT` | 30 minutes from the urgent alert |
| `BACKUP_RETRY` | 10 minutes; one retry per call |
| `BACKUP_CALLBACK` | 20 minutes after the local contact agrees to go |
| `CALL_WINDOW` | 08:00–20:00 local time |
| `ELDER_DAILY_CONTACTS` | 2 scheduled contacts (10:00 and 12:00), plus auto-replies to their own messages |
| `BACKUP_DAILY_CALLS` | 4 automated calls at most (request, one retry, callback, one retry) |

**States:** `SCHEDULED`, `AWAITING_ELDER`, `PRIMARY_ALERTED`, `BACKUP_CALLING`, `BACKUP_CHECKING`, `NEEDS_PERSON`, `CONFIRMED`, `EXPIRED`.

`NEEDS_PERSON` means nothing further is automated. The alert stays open in the caregiver app, the pharmacy view pins the row, and only a person can close it.

**Reasons:** `ac` (reply 2), `help` (reply 3), `unclear`, `no_reply`, `backup_says_help`, `door_no_answer`, `backup_no_report`.

### 8.3 State table

The engine is one pure function, `step(episode, event) → (episode, actions)`. It performs no I/O; the caller sends the messages listed under Actions. Each row is one unit test.

| # | State | Event | Condition | Actions | Next state |
|---|---|---|---|---|---|
| 1 | SCHEDULED | Check-in due (10:00) | Person opted in | Send the check-in by the chosen channel | AWAITING_ELDER |
| 2 | AWAITING_ELDER | Reply 1 | — | Tell the primary contact | CONFIRMED (by self) |
| 3 | AWAITING_ELDER | Reply 2 | Has primary contact | Auto-reply 211; urgent alert to primary (reason `ac`); start the 30-minute timer | PRIMARY_ALERTED |
| 4 | AWAITING_ELDER | Reply 3 | Has primary contact | Auto-reply 911; urgent alert to primary (reason `help`); start timer | PRIMARY_ALERTED |
| 5 | AWAITING_ELDER | Any other reply | Has primary contact | Urgent alert to primary with the exact words (reason `unclear`); start timer | PRIMARY_ALERTED |
| 6 | AWAITING_ELDER | Reply 2, 3 or other | No primary; local contact opted in | Auto-reply and reason as in rows 3–5; call the local contact (request) | BACKUP_CALLING |
| 7 | AWAITING_ELDER | Reply 2, 3 or other | No primary; no local contact | Auto-reply and reason as in rows 3–5 | NEEDS_PERSON |
| 8 | AWAITING_ELDER | 12:00, no reply | Has primary contact | Automated call to the older adult; urgent alert to primary (reason `no_reply`); start timer. No 211 or 911 message | PRIMARY_ALERTED |
| 8a | AWAITING_ELDER | 12:00, no reply | No primary contact | Automated call to the older adult. No 211 or 911 message | AWAITING_ELDER |
| 9 | AWAITING_ELDER | 12:00 call unanswered | No primary; local contact opted in | Set reason `no_reply`; call the local contact (request) | BACKUP_CALLING |
| 10 | AWAITING_ELDER | 12:00 call unanswered | No primary; no local contact | Set reason `no_reply` | NEEDS_PERSON |
| 11 | PRIMARY_ALERTED | Primary taps "I reached her" | — | Close the alert | CONFIRMED (by family) |
| 12 | PRIMARY_ALERTED | Primary taps "Ask [name] to check on her" | Local contact opted in; inside call window; under daily cap | Call the local contact (request, "asked us to call you") | BACKUP_CALLING |
| 13 | PRIMARY_ALERTED | 30 minutes, no action by primary | Local contact opted in; inside call window; under daily cap | Call the local contact (request, "listed you as"); tell the primary | BACKUP_CALLING |
| 14 | PRIMARY_ALERTED | 30 minutes, no action by primary | No local contact, or a condition in row 13 fails | Remind the primary | NEEDS_PERSON |
| 15 | BACKUP_CALLING | Local contact presses 1 (can go now) | — | Play the thank-you line; tell the primary; schedule the callback in 20 minutes | BACKUP_CHECKING |
| 16 | BACKUP_CALLING | Local contact presses 2, or any other key | — | Tell the primary the contact can't go | NEEDS_PERSON |
| 17 | BACKUP_CALLING | No pickup | First attempt | Retry once in 10 minutes | BACKUP_CALLING |
| 18 | BACKUP_CALLING | No pickup | Second attempt | Tell the primary the contact couldn't be reached | NEEDS_PERSON |
| 19 | BACKUP_CHECKING | Callback: presses 1 (saw her, she's OK) | — | Tell the primary; close the alert | CONFIRMED (by local contact) |
| 20 | BACKUP_CHECKING | Callback: presses 2 (she needs help) | — | Play the 911 line; urgent alert to primary (reason `backup_says_help`) | NEEDS_PERSON |
| 21 | BACKUP_CHECKING | Callback: presses 3 (no answer at the door) | — | Play the 911 line; urgent alert to primary (reason `door_no_answer`) | NEEDS_PERSON |
| 21a | BACKUP_CHECKING | Callback not picked up | First attempt | Retry once in 10 minutes | BACKUP_CHECKING |
| 22 | BACKUP_CHECKING | Callback: any other key, or not picked up on the second attempt | — | Urgent alert to primary (reason `backup_no_report`) | NEEDS_PERSON |
| 23 | Any open state | Older adult replies 1, or answers a call with 1 | Reason is empty, `no_reply` or `unclear` | Tell the primary; cancel any pending call to the local contact and, if one was asked, send them the closing text | CONFIRMED (by self) |
| 23a | Any open state | Older adult replies 1 | Reason is `ac`, `help` or a `backup_` reason | Tell the primary "Rosa now says she's OK"; add to the timeline. The problem she reported may still be there, so someone else must close it | Unchanged |
| 24 | Any open state | Primary taps "I reached her" | — | Cancel any pending call to the local contact and, if one was asked, send them the closing text | CONFIRMED (by family) |
| 25 | Any open state | Pharmacist logs "Reached — OK" | — | Show the entry to the primary; cancel any pending call to the local contact and, if one was asked, send them the closing text | CONFIRMED (by pharmacist) |
| 26 | Any open state | Pharmacist logs any other outcome | — | Add to the timeline | Unchanged |
| 27 | AWAITING_ELDER, PRIMARY_ALERTED or NEEDS_PERSON | 20:00, call window closes | — | Start no new automated contact; flag "Unresolved today" | NEEDS_PERSON |
| 27a | BACKUP_CALLING or BACKUP_CHECKING | 20:00, call window closes | — | Let the retry and callback already promised finish (rows 15–22); if the episode is then not confirmed, flag "Unresolved today" | Unchanged |
| 28 | Any open state | The day ends, or HeatRisk for the day falls below 3 | — | Carry the episode into history as "Unresolved". Never convert it to OK. A CONFIRMED episode is left as it is | EXPIRED |
| 29 | Any state | The same event delivered twice | — | No new actions | Unchanged |
| 30 | PRIMARY_ALERTED, BACKUP_CALLING, BACKUP_CHECKING or NEEDS_PERSON | Older adult replies 2, 3 or anything unclear | — | Auto-reply as in rows 3–5; update the reason; tell the primary | Unchanged |
| 31 | CONFIRMED | Older adult replies 2, 3 or anything unclear on the same day | — | Reopen the episode and handle the reply as in rows 3–7 | As rows 3–7 |

"Open state" means AWAITING_ELDER, PRIMARY_ALERTED, BACKUP_CALLING, BACKUP_CHECKING or NEEDS_PERSON. "Tell the primary" is skipped when there is no primary contact.

Clarifications:

- **Reason.** A row changes the reason only when it names one. Otherwise the reason set earlier is kept.
- **"No action by primary"** in rows 13 and 14 means the caregiver has tapped neither "Ask [name] to check on her" nor "I reached her". "Call Mom" opens the phone dialer; it is not an engine event and does not stop the 30-minute timer.
- **The ask button exists only in PRIMARY_ALERTED**, and only while row 12's conditions hold. A local contact is asked at most once per episode.
- **When a guardrail blocks a call to the local contact** in rows 6, 9 or 13 (G3, G4 or G7), the engine places no call, moves to NEEDS_PERSON and tells the primary if there is one.
- **A spoken "yes"** on a voice call counts as pressing 1. In the demo this is simulated; understanding free speech is T4.

**Pharmacy view status, derived from the episode:**

| Pharmacy status | Episode |
|---|---|
| Confirmed | State is CONFIRMED. The row records who confirmed: self, family, local contact or pharmacist |
| No response | Not confirmed, and the reason is `no_reply` or no reply has arrived yet |
| Needs help | Not confirmed, and the reason is `ac`, `help`, `unclear`, `backup_says_help`, `door_no_answer` or `backup_no_report` |

### 8.4 Guardrails

| ID | Rule | Tier |
|---|---|---|
| G1 | Any doubt is a problem. An input the table does not name never leads to CONFIRMED. | T1 |
| G2 | Only a person closes an open episode. No timer, retry limit or day boundary marks anyone OK. | T1 |
| G3 | HeatCare starts a check-in, the 12:00 call or a request to a local contact only inside `CALL_WINDOW`. Once a request call has been placed, its one retry and its callback are always completed, even after 20:00, because the local contact was told to expect them. An auto-reply to a message the older adult sends is always sent, at any hour. | T1 |
| G4 | Daily caps: `ELDER_DAILY_CONTACTS` and `BACKUP_DAILY_CALLS`. A cap blocks new calls; it does not close an episode. | T1 |
| G5 | HeatCare never contacts emergency services. | T1 |
| G6 | No 211 or 911 message goes to an older adult who has not replied. | T1 |
| G7 | A local contact is called only after replying YES, and only about the one person who named them. | T1 |
| G8 | Messages to a local contact come only from the templates in §8.5 and pass the privacy check in §8.6. | T1 |
| G9 | Delivering the same event twice changes nothing (row 29). | T1 |
| G10 | A global switch stops all new automated calls and tells every caregiver with an open episode. | T3 |
| G11 | A watchdog finds episodes that have not moved and surfaces them to the caregiver and the pharmacy view. | T3 |

### 8.5 Message templates (fixed text, never generated)

**To the older adult**

| Use | Text |
|---|---|
| Opt-in (changed in v0.8) | "Dana set up HeatCare heat check-ins for you. Your status is shared with Dana and Mesa Community Pharmacy. If you need help or we can't reach you, we may tell Elena and ask her to knock. Reply YES to join." |
| Check-in | "Hi Rosa, it's very hot today. Reply 1 if you're OK, 2 if your AC isn't working, 3 if you need help." |
| Auto-reply to 2 | "Thanks, Rosa. We're letting Dana know now. For a free ride to a cooling center, call 211." |
| Auto-reply to 3 | "If this is an emergency, call 911 now. We're letting Dana know." |
| Voice call | "This is HeatCare, calling for Walter. It's very hot in Mesa today. Press 1 if you're OK, 2 if your AC isn't working, 3 if you need help, or just say yes." |

When there is no primary contact, the phrases about letting Dana know are left out.

**To the local backup contact (new in v0.8)**

| Use | Text |
|---|---|
| Opt-in | "Dana listed you as a nearby contact for Rosa on HeatCare. On very hot days we may call and ask you to knock on her door. Reply YES to agree, or STOP to decline." |
| Request call | "This is HeatCare, calling for Elena. {who}. It's very hot in Mesa today and {reason}. Can you knock on her door in the next few minutes? Press 1 if you can go now. Press 2 if you can't." |
| `{who}`, caregiver tapped | "Dana asked us to call you about Rosa" |
| `{who}`, automatic, family on file | "Dana listed you as Rosa's nearby contact" |
| `{who}`, no family on file | "Walter listed you as his nearby contact" |
| `{reason}` for `no_reply` | "she hasn't answered our check-in" |
| `{reason}` for `ac` | "she says her air conditioning isn't working" |
| `{reason}` for `help` or `unclear` | "she may need help" |
| After pressing 1 | "Thank you. We'll call you back in 20 minutes to ask how she is. If you think it's an emergency, call 911." |
| After pressing 2 | "Thank you. We'll let Dana know." |
| Callback | "This is HeatCare, calling back about Rosa. Press 1 if you saw her and she's OK. Press 2 if she needs help. Press 3 if no one answered the door." |
| After callback 1 | "Thank you. We've let Dana know." |
| After callback 2 | "If this is an emergency, call 911 now. We're letting Dana know." |
| After callback 3 | "Thank you. We're letting Dana know now. If you're worried about her safety, call 911." |
| Closing text, when someone else confirms first | "Thank you, Elena. Rosa has checked in and is OK. We won't call you back." |

Pronouns and names are filled from the episode. When there is no primary contact, the phrases about letting Dana know are left out. The three reason phrases are the only situational detail a local contact ever hears.

**To the caregiver, about the local contact (new in v0.8)**

| Moment | Text in the app |
|---|---|
| Button | "Ask Elena to check on her" |
| Request placed | "Calling Elena…" |
| Automatic request | "You haven't responded, so we called Elena." |
| She agreed | "Elena is going over. We'll call her back at {time}." |
| Saw her, OK | "✓ Elena saw Mom at {time}. She's OK." |
| Needs help | "Elena says Mom needs help. Call her now. If it's an emergency, call 911." |
| No answer at the door | "No one answered the door. Call Mom now. If you're worried about her safety, call 911." |
| Can't go | "Elena can't go right now." |
| Not reached | "We couldn't reach Elena." |
| No report | "Elena hasn't reported back. Call Mom now." |

### 8.6 Privacy check on everything sent to a local contact

Every rendered message to a local contact is checked with the person's and the contact's first names masked, so a name can never trip the check. The message is rejected if it contains any of the following, case-insensitive:

- words starting with `medic`, `pill`, `drug`, `prescri`, `pharmac`, `doctor`, `diagnos`, `health`, `hospital`, `clinic` or `illness`
- the whole words `med`, `meds`, `dose`, `doses`, `dosage`, `condition`, `conditions` or `sick` ("air conditioning" does not match)
- any medicine name or brand name on file for that person
- any class name in the guidance library (§9.3)

A rejected message is not sent and the episode moves to NEEDS_PERSON with the primary contact told. Because the templates are fixed, this check should never fire; it exists so that a later edit to a template cannot leak anything.
