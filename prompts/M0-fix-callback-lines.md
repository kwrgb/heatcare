# M0 fix: what the local contact hears after the callback

New Bob task ("New Task" first). Mode: **Agent**. No recording needed.

```
@/escalation/engine.py @/escalation/templates.py @/tests/test_state_table.py @/docs/spec/01-escalation.md

Section 8.5 of the spec gives the local contact a different sentence after each callback answer:
- After callback 2: "If this is an emergency, call 911 now. We're letting Dana know."  (template key local_callback_2)
- After callback 3: "Thank you. We're letting Dana know now. If you're worried about her safety, call 911."  (template key local_callback_3)
Each has a variant for an older adult with no primary caregiver: local_callback_2_no_primary and local_callback_3_no_primary. All four templates already exist in escalation/templates.py.

The current code is wrong in two ways. In engine.py the action "play_911_line" always carries template_key "local_callback_2":
1. Row 21 (callback key 3, no answer at the door) plays the sentence for key 2.
2. When the episode has no primary (has_primary is False), rows 20 and 21 still use the sentence that says "We're letting {primary} know", although nobody is told.

Step 1. Add these tests to tests/test_state_table.py and run them. They must FAIL before you change engine.py:
- test_row_20_plays_the_callback_2_line: has primary, callback key 2 → the action named "play_911_line" has template_key "local_callback_2".
- test_row_21_plays_the_callback_3_line: has primary, callback key 3 → the action named "play_911_line" has template_key "local_callback_3".
- test_row_20_no_primary_uses_the_no_primary_line: no primary, callback key 2 → template_key "local_callback_2_no_primary".
- test_row_21_no_primary_uses_the_no_primary_line: no primary, callback key 3 → template_key "local_callback_3_no_primary".

Step 2. Fix engine.py. Keep the action name "play_911_line", its recipient "local_contact" and its place in the action list; change only the template_key it carries. Keep the state table as data. Do not change any other row, any state, any reason, or escalation/templates.py.

Step 3. Run the full suite with `.venv/bin/python -m pytest -q` and show me the result. All tests must pass (695 existing + the 4 new ones).

Then commit:
git add -A && git commit -m "M0 fix: callback lines for answer 3 and for an older adult with no primary"
```

**Done when:** the four new tests failed first, then pass, and the whole suite is green. Tell Claude "callback fix done"; Claude then removes the workaround in `api/demo_session.py` and logs the session.

Background (for the user, not for Bob): found on Dec 2 while building the demo session. Until Bob fixes it, the session picks the right sentence for answer 3 itself, so the demo already shows the correct text. The no-primary case does not occur in the demo scenario (Walter has no local contact).
