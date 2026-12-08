# M0 fix: row 31 does not handle the reply

New Bob task. Mode: **Agent**. Record the screen: this is the "Bob fixes a failing test" clip for the submission.

```
@/escalation/engine.py @/tests/test_state_table.py @/docs/spec/01-escalation.md

Row 31 of the state table says: CONFIRMED + older adult replies 2, 3 or anything unclear on the same day → "Reopen the episode and handle the reply as in rows 3–7".
The current code only changes the state and emits a placeholder action "reopen_and_handle" to the primary, even when there is no primary. It sends no 211 or 911 auto-reply, no urgent alert, starts no 30-minute timer, and places no call to the local contact.

Step 1. Add these tests to tests/test_state_table.py and run them. They must FAIL before you change engine.py:
- test_row_31_reply_2_with_primary: CONFIRMED, has primary, reply 2 → state PRIMARY_ALERTED, reason ac, actions are exactly the same as row 3 (auto_reply_211, urgent_alert_primary, start_primary_timer), closed_by is None.
- test_row_31_reply_3_no_primary_with_local: CONFIRMED, no primary, local contact opted in and not yet asked, reply 3 → same result as row 6 (911 auto-reply without the primary phrase, call to the local contact, state BACKUP_CALLING, local_contact_asked True).
- test_row_31_unclear_no_primary_no_local: CONFIRMED, no primary, no local contact, reply "maybe" → same result as row 7 (state NEEDS_PERSON, reason unclear, no action addressed to a primary).
- test_row_31_no_placeholder_action: no action named "reopen_and_handle" is ever returned.

Step 2. Fix engine.py so row 31 reuses the logic of rows 3–7 for the same reply instead of a placeholder. Keep the state table as data. Do not change any other row's behaviour.

Step 3. Run the full suite with `.venv/bin/python -m pytest` and show me the result. All tests must pass (124 existing + the new ones).

Then commit:
git add -A && git commit -m "M0 fix: row 31 reopens and handles the reply like rows 3-7"
```

**Done when:** the new tests failed first, then pass, and the whole suite is green. Tell Claude the recording file name and the Usage number.
