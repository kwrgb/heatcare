# PLAN — Interactive mode and the review fixes (v1, approved by the team on Dec 2)

**Written:** Dec 2, 2026 by Claude (not Bob). **Builds on:** PLAN-M3 and PLAN-M4 (Bob), PRD revision 0.8.2, `docs/reviews/HeatCare-UX-VD-Review-20261202.md` (sections 4 and 5).
**Goal:** a judge can play the story (in the video, and later in a public sample-only demo) and come away knowing what HeatCare is, what the AI does, and how Rosa and Walter end up confirmed.

## 0. Rules that do not change

- No message wording in the browser. Every new text (opening story, plan reasons, cooling-center scene card, pharmacist log entry) goes in `scenario/data.py` or `escalation/templates.py`, with tests. PRD §8.5 stays the source for engine messages.
- Model output through `textContent` only. The AI badge shows the truth. Every simulated element keeps a small "Simulated" label, in one quiet style. The safety sentence appears on every screen with medicine information. Levels always show number and word.
- The M0 engine is not changed: everything below uses its existing events (`elder_reply`, `primary_tap_ask`, `primary_tap_reached`, `primary_timeout`, `local_key`, `local_no_pickup`, `callback_key`, `callback_no_pickup`, `elder_call_unanswered`, `retry_due`, `pharmacist_log`, `heatrisk_below_3`, `day_ends`, …). If a gap turns up, a fix prompt goes to Bob.
- The current Guided mode stays untouched as the fallback until Interactive mode passes section 3.
- No live AI call without asking first. Front-end work runs on the sample provider.
- Web work uses the `modern-web-guidance` skill where it can run.

## 1. Slices, in build order

Each slice ends with tests and screenshots, and is committed on its own.

| # | Slice | What | Review fixes covered |
|---|---|---|---|
| A | **Wording and small fixes (helps the fallback too)** | Tuesday push names the medicines and links the plan (PRD §7.2 item 10); the plan card lists which medicines need care and why, with "Source: CDC" (§7.2 item 11); pharmacy status "Confirmed OK by local contact"; small fixes (notch, step-2 safety sentence, "4 match" count, stale Elena text, level words in the forecast strip); one quiet "Simulated" style; type scale for 1080p video (body ≥ 16 px at 1920) | 2, 6, 7, 9 |
| B | **Demo session (back end)** | One in-memory session: clock, both episodes, setup (medicines, answers, opt-ins), plan, each person's message feed, pending timers. `GET /api/demo/state` (with a version number), `POST /api/demo/act` (actor, action, payload), `POST /api/demo/clock` (+10 min, +30 min, jump to a time, next day), `POST /api/demo/reset`. Moving the clock fires due events in time order: the 06:00 forecast, the 10:00 check-in, the 12:00 retry, the engine's own timers (30-minute caregiver timeout, 20-minute callback, 10-minute retry). Screens poll the state about once a second (simpler than server-sent events; enough for a demo). Reuses `run_step`, so every text still comes from the templates | base for C–E; P2 branches work automatically |
| C | **Dana's app (`/app`, mobile page)** | Tabs Today / Medicines / Setup. Setup: permission, take a photo or choose from the library (`<input type=file accept=image/*>`), plus **"Use the 6 demo bottles"** (needed in sample mode, because the sample provider only knows the six scenario files and abstains on anything else); edit every name, choose the refused one, four questions, local contact, opt-ins. Today: alerts, the plan with medicine reasons, the urgent alert with Call Mom / Ask Elena / I reached her. Runs in the Xcode iOS Simulator (server with `--host 0.0.0.0`) and inside the stage | 2, 8 (recognition as a visual moment: large photos, reading state, the refusal as its own card) |
| D | **Stage (`/`)** | **Opening story screen** (Mesa 113 °F, Rosa 78 alone with heat-sensitive medicines, Dana 1,400 miles away, the pitch line; text from `scenario/data.py`). **Focus system:** the active person large, the others dimmed; Elena and Walter compact until used. Rosa: typed reply plus quick replies 1 / 2 / 3 / YES. Elena: keys 1 / 2 / 3 when called, "Don't pick up". Walter: keys, "Say yes", "Let it ring". Clock bar with "next due" events. **Resolution beat** after Elena's "saw her": a timeline across the stage (10:07 Rosa replied 2 → 10:09 Dana asked Elena → 10:29 Elena saw her) and the **cooling-center scene card** (Simulated: Elena helps Rosa get a 211 ride). Dana's phone on the stage shows the same `/app` page | 1, 4, 5 |
| E | **Pharmacy view** | Headline "These people need you" (exceptions first, Walter's reason "no family or local contact on file"); **Log outcome** (Reached — OK / needs follow-up / Couldn't reach / No action) sends `pharmacist_log`; a short "Pharmacist calls Walter" beat, then Walter moves to Confirmed (by pharmacist), 36 / 3 / 1. Still assigns nothing (PRD §5.6) | 3 |
| F | **New bottle photos** | When D1–D6 arrive: sample results keyed to the new files; one live recognition run on the six photos only (6–12 calls, asked first) | 8 |

## 2. Questions to decide later (not blocking A–B)

- Whether the old Guided mode is rebuilt on top of the session (one code path) once Interactive mode passes, or kept as it is.
- Public demo: hosting and the sample-only setup (after the slices).

## 3. Done when (and what would prove it wrong)

- `pytest` all green, with new tests for the session, the clock and every new text.
- Every P1 and P2 branch can be played by hand and ends in the engine's documented state; no click leaves a screen without an update.
- No console errors and no horizontal overflow at 1920, 1280, 820 and 390; reduced motion respected.
- The handoff's 9 hard rules are checked on screen.
- **Cold read repeated** on new 1920×1080 frames by a fresh agent with no context, scored against the same five questions. It fails if the reader again says the AI is "a convenience at setup", cannot say what the pharmacist does, or gives less than 4/5.
- Dana's app checked in the Xcode iOS Simulator by the team.

## Who planned this

Approved Dec 2: this plan is Claude's, not Bob's. It extends Bob's PLAN-M3 and PLAN-M4. The log says "Claude (not Bob)", and the submission sentence becomes: "Bob planned milestones M0 to M5 and built the escalation engine and its test suite; we implemented the remaining milestones from Bob's plans, and planned and built the interactive demo mode on top of Bob's M3 plan, with other AI tools, as the organizers allowed."

## Changes during implementation

**Slice A (done Dec 2).** As planned, with these differences:
- Type scale: instead of changing every size, the stage (`main`) is enlarged as a whole with CSS `zoom` at 1700 px wide and up (the recording size), and the smallest labels were raised everywhere. Sizes are still in px, not rem; converting them is left for the stage rebuild in slice D.
- The plan card lists the three actions first and the medicine reasons under them, so the fluid-limit action stays in view on the phone.
- The refused bottle is shown first in the recognition list, and the medicine list is ordered by care needed, so the medicine Dana chose by hand (sertraline) is visible.
- An earlier push card shrinks to one line when the plan arrives.
- The Ready line shows a short fixed introduction (`INTRO` in `scenario/data.py`) until the opening screen of slice D exists.
- Phones (asked for by the team after seeing A): both phones are drawn at an iPhone's own size (393 x 852 points plus the frame) and scaled as a whole by `fitPhones()` in `web/app.js`, so their proportions are always a real phone's. The forecast strip moved to the top of the middle column to give them the height. This replaces the whole-stage zoom; the middle column, the step line and the pharmacy window are enlarged at recording size instead.
- Not done in A: the pharmacist count in "Confirmed by" (slice E, with the log-outcome work); step 13 wording about Walter (slice E).
- Checked: 13 steps at 1920, 1280, 820 and 390 px with no console error and no horizontal overflow (an overflow at step 13 on narrow screens, from a status pill that could not wrap, was found and fixed).

**Slice B (done Dec 2).** `api/demo_session.py` (the session), `api/routes/demo.py` (five routes), fixed texts and the pharmacist's timeline line in `scenario/data.py`, `tests/test_demo_session.py` (28 tests; 695 pass in total). As planned, with these differences and limits:
- One session per server process, guarded by a lock. Nothing is stored on disk; restarting the server starts again.
- Photos go to their own route, `POST /api/demo/photos` (multipart), and "Use the 6 demo bottles" is the action `dana demo_bottles`. `demo quick_setup` does the whole default setup in one call (for presenters and tests).
- The four situation answers and the local contact are the scenario's own; the session does not take other answers yet (slice C decides whether Dana's app edits them).
- A simulated call rings for 2 minutes of demo time, then counts as not answered. This number is the demo's, not the PRD's.
- Check-ins are modelled for Thursday only, as in the 13 steps. Friday and Saturday (also Level 3 or above) fire nothing.
- The plan is requested once, when the clock reaches Thursday 06:00. In live mode that is one model call; nothing else in the session calls a model except reading photos and matching the confirmed names.
- The roster's "Confirmed by" gains `pharmacist` only when it is above zero (PRD §7.5 item 29), so the earlier roster tests are unchanged.
- **Found in M0, not changed:** for the callback answer 3 ("no one answered") the engine names the same template as for answer 2, but PRD §8.5 gives answer 3 its own sentence. The session picks the §8.5 sentence; `escalation/engine.py` is untouched. A fix prompt for Bob can be written if the user wants the engine itself corrected.
- The lines Elena hears after "I can't" and after "saw her, she's OK" are in §8.5 but are not engine actions; the session renders them from the templates and runs the privacy check on them. The old page had the second one written in the browser.
- The existing stateless routes and the Guided page are unchanged and still work.

**Slice C (done Dec 2).** `web/app/` (index.html, app.css, app.js): Dana's app at `/app/`, on the demo session. Tabs Today, Medicines, Setup. 2 more tests (697 pass). Differences and limits:
- Photos Dana adds are kept in memory with the session and served at `GET /api/demo/photo/{i}`, so the stage can show the same pictures.
- Every name can be edited before confirming; a refused bottle starts empty and comes first. The name field offers the six scenario names as suggestions and never pre-fills a refused one.
- The four questions and the local contact are shown, not edited (they are the scenario's own).
- With the sample provider, a photo that is not one of the six demo bottles comes back "not read" (the sample results cannot read a photo and say so), and a typed name outside the six is shown as "Not checked". Reading a real photo needs the live provider.
- "Call Mom" shows a note that the call is simulated; it does not open the phone's dialer.
- The page has no clock of its own: time is moved from the stage (slice D). Until D exists the clock is moved through the API.
- Checked in headless Chrome at 393 x 852 with touch: setup from the first screen to "Setup done", the Tuesday alert, the plan, the urgent alert, "Ask Elena", "Elena saw Mom"; no console error, no horizontal overflow. Not yet checked in the Xcode iOS Simulator (the team).

**Bob's M0 fix (Dec 2, commit 391b588).** Bob ran `prompts/M0-fix-callback-lines.md`: 4 tests written first, then `play_911_line` picks the §8.5 sentence by callback answer and by whether there is a primary. The session's workaround is removed.

**Slice D (done Dec 2).** `web/stage/` (index.html, stage.css, stage.js): the interactive stage at `/stage/`. The guided page at `/` is unchanged apart from a Guided / Interactive switch in both headers. 2 more tests (703 pass). What it has, and where it differs from the plan:
- **Opening story** over the whole stage (three lines and the pitch line, from `STORY` in `scenario/data.py`), with "Start: Dana sets up HeatCare" and "Skip the setup". Shown once per run.
- **Dana's phone on the stage is the real `/app/` page** in a frame, so the stage and a phone never differ.
- **Focus:** the session's state now names who can act (`focus`) and one sentence about each (`hints`, from `HINTS`). Those people stay bright; the others are dimmed and can still be used. When only the pharmacy can act, the Pharmacy button is outlined.
- **Rosa** types a reply or taps 1 / 2 / 3 (YES during setup). **Elena** answers YES or STOP to the opt-in, presses keys when called, or does not pick up. **Walter** presses 1 / 2 / 3, says yes, or lets it ring.
- **Clock bar:** +1, +10, +30 minutes, Next day, and **Next event** (jumps to whatever is due next), with the next two due events named.
- **Outcome:** when Rosa is confirmed, a green block across the middle shows the confirming sentence, her timeline, and, after "AC isn't working" confirmed by Elena, the cooling-center scene card marked "simulated scene · not a HeatCare message".
- The pharmacy view on the stage is still the read-only roster; "Log outcome" comes in slice E.
- A new alert, plan or push now opens Today in Dana's app by itself (not while she is typing a name).
- The middle column scrolls inside itself when it is full, so the page does not grow past the screen on a wide display.
- Checked in headless Chrome: the default path from the opening to the pharmacy view by clicking only (18 screens) at 1920, 1280, 820 and 390 px; no console error, no horizontal overflow. An automated click inside the zoomed phone frame needs coordinates scaled by hand in Playwright; a real pointer is not affected (checked).
- Not done: the px sizes in `style.css` are still px (see slice A); the P2 branches are playable but were checked on the stage only through the API tests, not screen by screen.

**Direction change (the team, Dec 3), after using slices C and D.** The stage read like a slide deck: too many words, and it only held together along the script. Decided together:
- **Two surfaces, two jobs.** The stage tells the story (for the video). The app at `/app/` becomes something a visitor can try with their own bottle, opened from a QR code as a web page (no App Store, no TestFlight). The public link uses the live AI with a per-visitor limit. No link to a pharmacy chain's systems.
- **The stage becomes one picture** (SVG and CSS, no WebGL): a sun whose colour, rays and face are the HeatRisk level and whose place is the time of day; a new day is a sunset, a night and a sunrise (days skipped flick past, only the last rises in full; controls wait while it plays); Rosa's street with her house cut open; a ring under each person and a relay line (Rosa, Dana, Elena, Pharmacy) in one status language; tapping a person opens their phone. Geometric, minimal style. The sun stays out of Dana's app.
- Still to build in the scene: people's actions (Elena walks over, the ride to the cooling center, the pharmacist's call), the bottles and the AI moment in the picture, "Call Mom" ringing in Rosa's house, the pharmacy view's "Log outcome".
- The fixed "Mesa" in the M0 templates and the PRD are cleaned up once, after the product is finished.

**Scene stage, first version (done Dec 3).** `web/stage/` rewritten around the picture; the session, the engine and Dana's app are unchanged apart from the fixes below. 5 more tests (708 pass).
- Sun, sky per level, night and stars, the day card, the week as seven small suns in the clock bar.
- Houses and people are static; Rosa's room turns from cool to hot when she reports her AC.
- Rings and relay line, driven by the episodes: idle, their turn, handed on, needs help, confirmed, not taking part; each has a sign as well as a colour.
- Rosa's phone is a small card with her last messages and three replies that say what they mean; Elena's and Walter's calls open as cards. They open by themselves when that person can act, and close with ×.
- **Fixes from the team's run:** the first alert states the count the program computed (0, 1 or more; `level2_alert()` in `scenario/data.py`), and the app's line under the temperature does too; Thursday's check-ins end with Thursday (`day_ends`, row 28) and a reply on another day is not sent to that check-in; the "null" printed in the outcome block is gone with the block; the avatar no longer covers the name on the call cards.
- Known limits of this version: with the sample provider a plan outside the scenario is still the generic one; the pop-up cards cover the right side of the picture while open; on a phone-width screen the picture is small.

**Paper-theatre stage (done Dec 3).** After a set of mock-ups reviewed with the team (2.5D CSS, then Three.js after studying Papertrails by xikhar, MIT), the picture on `/stage/` is now drawn in WebGL as a paper pop-up on a revolving stage. This reverses "no WebGL" above; the SVG scene stays as the fallback (no WebGL, or `/stage/?flat`).
- `web/stage/book.js`: a module that only draws the demo state it is given. Rosa's street on the front of the stage, Walter's on the back, the back page as the wall between them. Every house is three thin cards (room, people, front wall); the front wall folds down to show the room. The book opens front to back with spring folds; the far side stands hidden until the back page is up.
- What the state drives: the HeatRisk level (sky, the sun's colour, rays and face, the light, the room's colour, how fast people breathe), night, the sun's height by the clock, Rosa's AC (broken once she reports it), Elena walking to Rosa's door while she is checking, Walter's landline shaking and ringing while HeatCare's call waits, a spotlight on whoever can act, and the side the stage faces (it turns to Walter when he is the only person on the stage who can act; a hand turn with the "Walter's street" button holds until that changes).
- Kept from the drawn scene, on top of the canvas: the temperature, the level in words and number, the time, and the relay line. Tapping a house opens that person's card as before; the drawn tap targets stay for the keyboard.
- Three.js r187 is served from `web/vendor/three/` (only the files used, MIT licence included), so the demo works offline. Credit: look and motion after Papertrails (numbers and ideas only, no code or art).
- Checked in headless Chrome (software WebGL) on the sample provider: the opening, Thursday 10:02 (Rosa's text), her AC reply, 10:32 to 10:52 (Elena going), 12:00 (the stage turns to Walter, his line rings), 20:00 (night); no console error. 708 tests pass. Not yet checked on a real GPU or in the recording setup (the team).
- Known limits: the cards on the right still cover part of the picture while open; Elena's walk and the cooling-center ride are not drawn as their own scenes yet; the pharmacy is shown as a building, its view is still the Pharmacy tab.
- Fixes after the team's first run on a Mac (Dec 3): the book is centred in the free part of the picture instead of shifted right; the cards stay docked on the right and the camera pans and moves in to whoever can act, so that person is never under a card (option A, chosen over moving the cards); the front roof no longer shadows the room; the sun stays above the roofs at every hour; the focus band of the tilt-shift sits lower so the name tags are sharp; name tags stand beside people, not in front of them; a card that already carries a phone's name no longer repeats it inside (the repeated title and its initial overlapped in the browser).
- Device slot (Dec 4, first part): the cards on the right become real-looking devices, one at a time. Rosa's is now a phone the size of Dana's (as far as the picture's height allows, above the relay line), open in her text messages with HeatCare; her replies are the keyboard's suggestion bar, each key showing exactly the text it sends and what it means. Anyone else who is waiting is a small button above the device ("Walter's landline · ringing"); choosing it turns the stage to that side. By default the device and the stage show the same side, and the camera frames the person whose device is open. Elena's phone (incoming-call screen, then a call with captions and a keypad) and Walter's landline (a desk phone with a small display and real keys) come next.
- Faces (Dec 4): one drawing per person (`web/stage/people.js`) for the stage puppets, the device faces and the relay line, with silhouettes kept apart: Rosa's white bun and glasses, Elena's long blond hair, Dana's short black bob, Walter's cap. Every device carries its owner's face over its top-left corner (Dana's phone too); the face pops in, ringed in amber, when a device opens. The relay nodes are the same faces, ringed in the colour of their state, with the state's sign as a small badge.
- Elena's phone (Dec 4): a real phone. Her texts with HeatCare in a messages app, with YES and STOP on the suggestion bar; a call from HeatCare opens the incoming-call screen (Answer, or Don't pick up), and once answered, the call with what she hears as captions and round keys for 1 and 2. Walter's landline (a desk phone with a small display and real keys) is still to do.
- Dec 4, second part (decided with the team):
  - Identity strip: every device carries one strip above it (face, name, how the person is related to Rosa or Walter, "simulated", close), the same for Dana, Rosa, Elena, Walter and the pharmacist. It replaces the floating faces and the old captions.
  - Walter's landline is a desk phone. When HeatCare calls it rings: Pick up, or Let it ring. Picked up: the display says he is on a call, the message is shown as a caption, keys 1, 2 and 3 light up with what each means, and "Say “yes”" stays possible. The keys stay, because a landline user reporting a broken AC or asking for help is part of the story.
  - The left column shows who watches over the person on the stage: Dana's phone for Rosa, the pharmacy's counter tablet for Walter (option A of two shown: a portrait tablet, readable in the column; a landscape monitor was too small). The tablet shows Walter's card first, with the four outcomes the pharmacist can log after calling him, then the other people of the day (synthetic). The stage also turns to Walter when only his pharmacy can act for him.
  - Automatic turns wait 2 seconds, so the moment that just happened (Dana's phone showing Rosa's answer) is seen before the stage turns.
  - Clock bar: +1, +10 and +30 minutes are gone from the demo (still there with `?debug`). Next event and Next day stay. Beside them, today's events on a line from 06:00 to midnight: done (grey), next (amber), now (a white mark).
  - Undo (`POST /api/demo/undo`): every action, clock move and photo upload first saves the story; Undo puts back the last one. A step that is refused saves nothing. Reset clears the history. A presenter's tool on the clock bar, never on anyone's phone. Five new tests (713 pass).
- Backlog, for the review pass at the end: hints at the branch points that invite a judge to try the other way ("Try: let it ring / pick up"), first at Walter's call, then wherever else a choice changes the ending.
- Opening on the stage (Dec 4): the text page is replaced, where WebGL works, by three beats played on the open book, full screen: "Thursday. 113°F in Mesa, Arizona." (the hot day as a flash-forward), "Rosa is 78 and lives alone." with "3 of her medicines make heat more dangerous." (the wall opens on the broken AC and the glowing medicines), "Her daughter Dana is 1,400 miles away." (the postcard swings down). One caption at a time, about 3.4 seconds each, a tap moves on, "Skip intro" goes to the end. Then the pitch alone, its second sentence in amber, with "Start: three days earlier, Dana sets up HeatCare" and "Skip the setup"; the stage then fades back to Monday with a "Three days earlier" card. Without WebGL, the same words on one page. The beats live in `scenario/data.py` (STORY), as every sentence does.

### Round: house lights and follow spot; paper map (Claude, not Bob)
- Lighting works like a theatre: the house lights (key, hemi, fill, sky glow, saturation) dim to about 34% during the opening and to about 62% in the demo when someone can act. A narrower follow spot lights the subject. Transitions take about 0.6 s.
- Opening beats: beat 0 lights the sun; beat 1 lights Rosa's room and pulses a glow over her medicines; beat 2 lights the map, with the camera tilting up and closing in.
- Dana's postcard is replaced by a paper map. It shows a hand-drawn US outline (a rough sketch, not a copy of any map), Dana's face at Chicago and Rosa's face at Mesa, and a dashed line that draws itself, labelled "1,400 mi". After the opening the map shrinks to 0.72 and stays in the sky.

### Round: curtain on load; tighter light on the sun (Claude, not Bob)
- Bug: for a moment after load, the page showed the old flat layout (phone, SVG street) before the 3D stage loaded, then the stage before the camera settled. Fix: a theatre curtain in the HTML covers the page from the first paint. It parts (1.1 s; a fade with reduced motion) once the page is built and the stage has drawn a few frames (capped at 3 s). The first opening line gets its full time after the curtain opens.
- Follow spot: 8° and a harder edge on the sun only, 16° on Rosa's room, 11° on the map. The cone eases between beats.

- Medicine glow fix: the shelf is now its own card in front of the room, with the warm glow behind it, centred on the three risky bottles. The glow had been drawn in front, so it washed the bottles out and turned grey in the dark.

### Round: paper look from papercraft (xikhar/papercraft, MIT; its rules and starting values, not its code) (Claude, not Bob)
- Cut edge: a thin dark-brown line at each cut-out's silhouette, a pale lip only on the lit (left) side, and the pale die-cut margin toned to card stock. The even cream band read as a sticker and glowed in the dark. Card side faces are tan, not cream.
- Coloured shadows: shadowed areas let some of the key through in amber by day and navy at night (Lambert shader patch).
- Paper sound: lower, duller, quieter, at least 0.55 s apart.
- Contact darkening at the base of standing pieces; standing pieces lean ±2–3°; the camera drifts slightly (about 0.7 % of the frame, 0.07 Hz).

### Round: street and Mesa yards (Claude, not Bob)
- A. The printed ground now has gravel yards, a paver path from each front door, a sidewalk with joints, a curb, and a dusty street with a dashed centre line, on both sides. Elena walks down her path, along the sidewalk and up Rosa's path (5 s, equal speed). Name tags, the cactus and the mailbox moved off the street onto the sidewalk and yards.
- B. Mesa yards: a palo verde tree (two printed planes slotted at 90°, airy crown, green bark), agaves, rock groups, and low block walls beside the paths. Colours are muted so the houses and people stay in front.

### Round: one thing at a time; setup screen; faces; paper curtain (Claude, not Bob)
- Pharmacy view: a "Back to the family view" button and Esc close it. From the stage, the pharmacy opens only when it is its turn.
- Elena's quick replies: YES is green (filled), STOP is red (outline, since it opts out of texts and is not a danger button). Labels stay.
- Setup first: while Dana's part of the setup runs (before the opt-in texts), only her phone is lit. The stage waits folded flat in the dark and cannot be clicked; the clock bar is put away except Reset. When her part is done (or skipped), the lights come up and the street rises.
- Dana's app, Setup: a 3-step bar (Permission · Medicines · About Mom); step 1 shows Mom's card (from the scenario), three lines with cut-paper icons, a large permission card that turns green, an orange Start button and a "Next:" line. The tab bar is hidden until setup is done.
- Rosa and Walter show the heat: calm at Level 0–1, a flat mouth and pink cheeks at 2, flushed with weary brows, a down-turned mouth and beads of sweat at 3–4. Device faces stay neutral.
- Curtain: four cut-paper layers each side (darker toward the back) and a layered valance, drawn once as SVG; front layer first, 0.1 s apart. The stepped frame that remains fades before the first line. With reduced motion it only fades.

### Round: Dana's app shows what the AI does (Claude, not Bob)
- One warm paper look across the app (cream page, dark ink, one orange action), like the stage. Small text one size larger.
- Setup is 4 steps: Permission · Medicines · Heat risk · About Mom.
- Step 2: each label card says what the AI did (brand name → generic name, spelling fixed, read from the label, or letters hidden and not guessed, with the hidden part drawn as blocks). Every card can be edited or retaken (new action `dana remove_medicine`, before confirming only). "How accurate is the label reading?" opens the test: 19/19 readable labels named, 7/7 hidden or blurred names left to the caregiver, 0 completed, against a dictionary lookup at 9/19. The numbers are read from the committed results file (`scenario.data.accuracy()`), not typed.
- Step 3 (new): the conclusion is the title ("3 of Mom's 6 medicines need extra care in heat"); her six labels, ringed by tier with an icon as well as a colour; each card shows her bottle, the name on the label, a plain word for the type and "On hot days, watch her for: …". "What CDC says" opens the library sentence, link and entry. The diuretic + ACE combination is a band between the two cards. Medicines not on the list fold into one row. The button stays at the bottom. Plain words and "watch for" items are by library entry in `scenario.data.MED_PLAIN` (taken from each entry's own wording; the M0 library is unchanged). The Medicines tab shows the same page.
- Step 4: each situation answer says what it changes; setup ends with the heat-readiness card (§7.1 step 8).
- Stage: while Dana sets up, her phone comes forward (up to 1.35×, toward the middle).
- The local server sends `Cache-Control: no-store` (a stale app.css had broken a run).

### Round: picking names, guided answers, Dana's phone put away (Claude, not Bob)
- Bug: the enlarged phone shrank on step 2. --danaBig was measured on the already scaled column; it now uses the untransformed height.
- Step 2 opens with a sample tray (6 made-up labels, "Use these 6 sample photos"); the user's own photos are a second choice.
- A name is chosen from a searchable list (`scenario.data.MED_NAMES`), never typed: alphabetical, nothing chosen in advance and nothing filtered by the visible letters, so HeatCare never completes a hidden name, not even as a suggestion. "Edit name" uses the same list. REFUSED_NOTE now says "Choose".
- About Mom: every choice is shown; in the demo only the story's answer can be tapped (the other choices are greyed with a lock, and a line says the answers follow Rosa's story). "Send the opt-in texts" opens once all four are answered.
- Story fix: on Monday her AC works (`SITUATION.has_working_ac` True, answer "Yes"). It fails on Thursday, and the story learns that from Rosa's reply. The sample plan already said "check that the AC is on and cooling".
- Dana's phone is put away when she has nothing to do or to see: the stage takes the whole width, and Dana becomes a chip above the stage's top right with one status line and a small phone. It comes out by itself for her turn and for 9 s after a new alert, plan or status; the chip opens or closes it by hand until the next event.
- Change (user's choice A): the put-away phone is a slim rail where the phone was (112 px: face, name, one status line, a small phone, "Open"), not a chip at the top right. The phone opens in the same place. The rail glows when something needs Dana but she closed it by hand. On Walter's side the pharmacist's tablet uses the same rail; it opens when the pharmacy can act.

### Round: Today page, news badge, one street at a time, Elena in the shade (Claude, not Bob)
- Dana's Today page in the paper style: the day's heat with the week's levels; urgent alerts first (three equal buttons); "Coming up · HeatCare does this for you" from `next_due`; the heat alert shows her bottles (photo and label name); the plan is a checklist Dana can tick (her own, nothing is sent) with "Why these medicines" as small cards (photo, plain word, "watch her for", What CDC says).
- Step 2 with the sample bottles follows the story: Edit name and Retake say so in a toast; the name list stays complete and searchable, but only the story's name can be picked, with the line "HeatCare itself never suggests a name".
- Dana's rail: news (alert, plan, status) no longer opens the phone; a red iPhone-style badge counts what she has not seen and the status line reads "N new · …". Her turn opens the phone.
- One street at a time: the other street's devices no longer show a card on this side; the turn button shows a red dot and "· ringing". A turn to a street where someone is waiting shows a "Meanwhile" card. The API lists Rosa's street before Walter's in focus and hints, so the headline matches the street on screen.
- Elena waits in her doorway, out of the sun, puts on a sun hat to go, and her face shows the heat like Rosa's and Walter's.

### Round: Rosa's story to its end, Dana's own schedule, the island (Claude, not Bob)
- Rosa's story is told to its end before the stage turns: Dana's turn counts as Rosa's street, and while Rosa's episode is open (awaiting her, Dana alerted, needs a person, Elena checking) the stage stays there. A device on the other street never opens over this one; the turn button pings.
- Ending (PRD 0.8.3, approved by the user): after the callback where Elena presses 1, Elena walks Rosa back to her own house and its window glows cool blue; a paper scene card says "Elena invites Rosa to cool off at her place until the AC is fixed." with "A neighbor's choice, not a HeatCare message."; then the bridge card "Rosa is safe. Across town, Walter has no one to knock." and the stage turns to Walter's street. State: `scene` (key, text, note, bridge), only when Rosa is confirmed by her local contact.
- Hints: while Elena is at the door, "Elena is at Rosa's door. Next: HeatCare calls her back at {time}. Press Next event." comes first; after the ending, the bridge line with Walter's 12:00 call.
- Dana's "Coming up" is her own list (`dana_next`): only what concerns Mom, in her words; no Walter, no generic retry once Mom has answered, no 30-minute timer once Dana has acted. The stage bar labels that timer "Dana's 30 minutes end (she has already acted)".
- Dana's app: a Dynamic Island banner for an urgent alert (with Open) and for the moment Mom is confirmed safe (6 s); other news uses the badge only. Call Mom opens a simulated call sheet (End call), then the line "Reached her? Tap I reached her. Can't reach her? Ask Elena." The greyed Ask button says why ("HeatCare called Elena at 10:00"). The status lines after an alert are a timeline with times inside the alert card, which turns green with "✓ Confirmed" once Mom is safe.
- Stage: Rosa's 1/2/3 show only while a question waits; after she answers, "Replied ✓". Elena's call keys are larger (118 px) with the meaning inside.
- Tests: 717 pass (2 new).

### Round: Skip the setup = the recommended setup; Rosa and Elena say YES themselves (Claude, not Bob)
- Fix: the app no longer stops at start when its page has no island or call-sheet slot (it makes them).
- "Skip the setup" fills Dana's four steps with the story's answers and sends the opt-in text (`quick_setup` with `replies: false`); Rosa and then Elena reply YES on the stage themselves, which teaches the audience how to act before Thursday. Dana's rail shows no badge for what she set up herself.
- When the recommended setup finishes, Dana's app opens Today with the toast "Set up with the recommended answers. You can review them in Setup." (`setup.quick`).
- Tests: 718 pass.

### Round: the opening screen, version A (Claude, not Bob)
- Wording chosen by the user from four previews: title "Heat alerts warn you. HeatCare makes sure someone actually knocks."; subtitle "For older adults who live alone. Mesa, Arizona, in a July heat wave."; primary "Start the story" with the line "Monday: Dana sets up HeatCare for her mom."; secondary "Use the quick setup"; the simulated note says "pharmacy list" instead of "roster". All from `/api/scenario`.
- Visual fixes approved from a side-by-side preview: a darker, slightly blurred left side behind the words (the stage stays visible on the right), a clearer outline on the secondary button, the start line and the simulated note at 16 px and fully opaque, the subtitle near-white.
- The PRD's §1 pitch line still reads "Alerts tell you something is wrong…": not changed without the user's approval.
- Follow-up (user): the start line drops "1,400 miles away" (the distance stays in the third opening line and on the stage map; next to "sets up" it clashed with taking photos). In step 2 of Dana's app, "Choose photos" now comes before "Take a photo": a caregiver far away usually gets the photos from her parent.

### Round: review fixes, focus mode, picker, demo notes (Claude, not Bob)
- Bugs: the red plinth under the stage is gone (its top shared the table plane and flickered; its corner showed as the stage turned). Step 3's bottom safety line sits on a solid strip (it covered card text). A misspelled label shows the corrected name ("Quetiapine 25 mg"), and "25mg" reads "25 mg".
- Dana's setup is a focus mode: the stage is nearly black, the view switches and the clock bar are put away (Reset stays, bottom right).
- The medicine picker opens with the story's name in view and briefly marked; the list stays complete and alphabetical (nothing is suggested).
- Wording: "5 read · 1 needs you"; chips "Letters hidden" and "Brand → generic"; the hidden-name note "HeatCare won't guess a hidden name. Choose it yourself."; picker hint "Pick the name from her prescription. Not listed? Retake the photo."
- Demo notes are closable yellow "Demo" sticky notes, not app text.
- Noted for later (user, Dec 4): the final deliverable is a voiced-over screen recording. Plan when we get there: a recording mode in the presenter menu (guidance bubbles and demo notes hidden, a click ripple kept, presenter menu hidden, 1920×1080), manual recording first, scripted autoplay only if timing needs it. The Guided mode goes into the presenter menu and is decided after the video.

### Round: one thing at a time; the stage faces the audience (Claude, not Bob)
- Approved from previews. The header keeps HeatCare, the scene and the AI badge, plus "⋯ Presenter": a popover (Popover API, `popovertarget`; Esc and a click outside close it) holding Reset, Undo, Family/Pharmacy, a link to the Guided mode (kept until the video is recorded), the week strip, the day timeline, Next day and the due list.
- The bar keeps the simulated clock and one big Next event that names what comes next ("Tue 06:00 · Forecast reaches Level 2"); it is quiet while a person in the story still has something to do.
- The ring: a pulsing outline on the one thing to tap now, the rest dimmed a little, and a short line beside it ("Tap YES", "Tap YES, or STOP", "Tap a reply", "Answer the call, or let it ring", "Press a key", "Dana's turn…", "Press Next event"). Chosen from who can act; none during the opening, Dana's setup, Rosa's ending or with the presenter menu open.
- The stage is front-facing and centred: the camera no longer leans toward the acting person (only the opening beats move in); with a card open it slides aside and steps back so the whole street fits. The heat readout is small, on a dark card in the top-left corner.
- The wait hint reads "Nobody has anything to do right now. Press Next event to move the clock on."
- Follow-up (user): one scene only. The drawn SVG fallback and the `?flat` switch are gone; without WebGL the stage area says "This demo needs a browser that can show 3D." with a line on which browsers to use. The SVG stays only as the layer for the heat readout and the tap targets over the paper theatre.

### Round: the live demo's story: one real choice, a result card, a closing card (Claude, not Bob)
Direction agreed with the user: the stage is a story on rails with a few choices that change the outcome ("B"); the live demo comes first, and the video will be a recording of it (no second build, timing by editing). The Elena-does-not-answer branch stays possible but is not offered as a choice in this version (it ends with "We couldn't reach Elena.", not with a knock).
- Dana's choice (`dana_choice` in the state while she is alerted and has not acted): a paper card on the stage, "What does Dana do?", with "She asks Elena now" (the same action as the button on her phone) and "She's in a meeting": a "30 minutes later" card, then the clock moves to the engine's own primary timeout and HeatCare calls Elena itself. The timeout comes from `escalation.constants.PRIMARY_TIMEOUT`.
- Result card (`outcome`, a modal `<dialog>`): after Rosa is confirmed (after the neighbor scene when there is one): who saw her, when, minutes after Dana was alerted, how it happened, and the other path's time (20 against 50 minutes). "Try another path" restores the checkpoint taken when Thursday's check-in went out (`demo replay`, setup kept, `replay` counter in the state); "Continue" goes on (bridge card, Walter's street).
- Closing card (`closing`): when both check-ins are closed, one line per street and the pitch; "Try another path" or "Start over".
- The ring also covers Walter's landline (pick up or let it ring; a lit key or "yes"), the pharmacist's log buttons and Dana's choice; none while a card is open.
- Tests: 721 pass (3 new).
- Story outline for the video (drafted, not yet approved; kept here for when the video is made): one path, the one where Dana does not act; 9 shots, about 2:55.

### Round: two full passes through the story, and what they turned up (Claude, not Bob)
Walked in a browser from the curtain to the closing card: the manual setup; quick setup; Rosa replies 1, 2, 3 or does not answer; Dana asks, is in a meeting, or reaches her mom; Elena answers both calls; Walter picks up or lets it ring; the pharmacist logs "Reached — OK" or "Couldn't reach"; "Try another path" from the result card and from the closing card; "Start over". No page errors at the end.
Fixed on the way:
- App, step 4: "Send the opt-in texts" sat below the fold; it now stays docked at the bottom, with "Answer all 4 questions to continue".
- Dana's alerts were easy to miss (only a badge while the line said nobody had anything to do): the line above the stage now says what she just got (heat alert; today's plan), and the ring first points at her phone, then at Next event. After the setup the line says the setup is done.
- Rosa can also not answer: a fourth, dashed choice "No answer" on her phone ("Noon" card, then the clock moves to the second contact). `rosa_silent` in the state.
- While Rosa's Thursday story is told, Walter's street waits: no second line about his landline, no ping on the turn button, the ring does not point at his street, and Next event does not stop at the end of his ring (`who` on those entries). The viewer can still turn the stage by hand.
- During Rosa's ending the line above the stage tells that scene and Next event is held; the ending waits on the stage's own clock, so a slow computer does not show the card before the walk is over.
- The second contact names who it is for ("No reply yet: HeatCare tries Walter again"). The quiet Next event says who it waits for.
- The result card's second button says "Go to Walter's street"; on the no-answer path it says first that Rosa did not answer the text or the second call.
- The closing card also comes when the pharmacist's call did not close Walter's check-in ("His check-in stays open for the pharmacy.").
- "Try another path" turns the stage back to Rosa's street at once. The ring dims the rest less (20 %). A passage card has the stage to itself (no phone over it) and wraps its line. "Skip intro" is gone from the pitch screen. The curtain's noise filters had invalid seeds (console errors).
- Tests: 724 pass (3 new).
Known, left as is: the opening's first caption starts while the curtain is still opening; HeatCare's short reply to Rosa after she answers is not shown because her phone closes when it is Dana's turn.

### Round: the last net (the neighbor could not settle it), and Walter's lane stays quiet (Claude, not Bob)
Found by the user: Rosa silent, Dana in a meeting, Elena says she can't go; the story stopped on Dana's phone (Call Mom did nothing; the hint said "Ask Elena", who had just said no). The engine (M0) is unchanged; the fix is in the demo layer and the app's own wording.
- `last_net` in the state while Rosa needs a person and the pharmacy has not logged a call: the engine's own line to Dana (`lead`), and `why` ("unavailable": Elena can't go or did not answer twice; "help": Elena went and says Rosa needs help).
- Stage: the choice card serves this moment too. "Who reaches Rosa now?" with "Her pharmacy calls" (five minutes pass, the pharmacist's tablet comes out on Rosa's street with her name on top, the pharmacist logs the call) and "Dana gets through" (five minutes pass, Dana reaches her). When Rosa needs help the card says so and Dana's call comes first.
- Results: `reached_last`, `reached_help`, `pharmacist_last`, and `open` (the pharmacy's call did not close her check-in: "Rosa's check-in is still open.", said as it is, with the 911 line). Every result carries the bridge to Walter's street while his check-in is open; the closing card takes Rosa's line from the result.
- App: Call Mom's sheet lets the person trying the demo decide ("She picks up" / "No answer"). The alert card says what is left when Elena could not settle it: "Keep trying Mom. Her pharmacy can see she isn't confirmed yet. If you think she's in danger, call 911." (new app wording, not from the PRD: for the user to confirm). The greyed Ask button gives the engine's own reason ("Elena can't go right now."). A confirmed card leads with the confirmation; the alert becomes the first line of its timeline.
- Walter's street waits completely while Rosa's story is told: his lane in the relay strip does not blink, no line above the stage, no ping; each hint carries whose street it belongs to (`hint_who`). "Elena didn't pick up. HeatCare calls her again at {time}." fills the gap after a missed call.
- Next event skips what shows nothing (the 30-minute timer after Dana has acted: `quiet`). The guide ring's animation no longer overrides the call button's pulse (two keyframes had the same name).
- Walked again in a browser, both streets to the closing card: the main line; Elena can't go (pharmacy reaches her; Dana gets through; pharmacy can't reach); Elena does not pick up twice; Elena says Rosa needs help; Call Mom from Dana's phone. No page errors. Tests: 729 pass (5 new).

### Round: what Dana has just received reads as news (Claude, not Bob)
Found by the user on Tuesday and Thursday: Dana's phone showed a wall of text with nothing marked as new, while the ring already pointed at Next event. Agreed first with previews; then built. No engine change.
- App, Today: the newest heat alert or plan sits right under the weather, above "Coming up" (only an open urgent alert and what happens next go before it). While it is the thing that just arrived it carries an outline and a "New" tag; on arrival it slides in, the outline pulses twice, and the rest dims for a few seconds (once per item; with reduced motion it is simply there).
- The heat alert's last sentence ("3 of Mom's medicines need extra care.") is bold and coloured: the server's sentence, split in the browser, not rewritten.
- The plan fits one screen: headline, three checklist items, then one row "Written from her medicines" with the three medicine chips and "Why ›", which opens the basis line and the per-medicine reasons with the CDC links (they were three large rows inline before).
- Older alerts and plans collapse to one line each ("Earlier · Tue 06:00 · Heat alert ›") and open on a tap.
- Stage, the ring in two steps: with Dana's phone open the ring sits on the new card inside the phone (its box is mapped out of the iframe every frame), nothing is dimmed, and the tip carries the line and a "Got it ›" button; only after that press does the ring move to Next event. With the phone docked the ring still says "Dana has news: open her phone". The tip's lines and the button word come from the scenario texts (`news_tip`, `plan_from`).
- Walked in a browser: Tuesday and Thursday on the phone alone and on the stage, then the main line to the closing card. No page errors. Tests: 730 pass (1 new).

### Round: Elena's call reads as a call (Claude, not Bob)
Found by the user: on Elena's phone the script was one small grey paragraph (the phone on the stage is drawn at about half size) and the meaning of each key was the smallest text on the screen. Agreed with previews (A: whole-row keys; B: round keys with a legend; A chosen, with the captions following the voice). The engine's script is not changed.
- After she picks up: who is calling sits in one row (HeatCare, "Automated call", the voice wave at the right). Under "Elena hears", the script is shown sentence by sentence, about one and a half times the old size; the question ("Can you knock on her door in the next few minutes?") is large and bold, the "Press 1…" lines quieter. On the call-back there is no question, so every line is at normal weight.
- The sentences appear as the voice gets to them (about five seconds for the request); the keys work from the first moment; the wave stops when the script ends. A redraw does not start the captions again. With reduced motion everything is there at once.
- Keys: one whole row each, the digit and its meaning ("I can go now", "I can't go"; three rows on the call-back). The ring's line is "Elena's choice: 1 or 2" ("1, 2 or 3").
- Walked in a browser: the request and the call-back, then the main line to the closing card. No page errors. Tests: 730 pass.
- Then, asked by the user: during a call Elena's phone is drawn larger. It may come down over the relay line (the line has nothing new while she listens), up to 1.35 times Dana's phone; at 1512×860 the phone grows from 0.52 to 0.63 of its size (about a fifth larger), at 1920×1080 to 0.85. Back to the normal size when the call ends. Narrow windows keep the smallest size, as before.

### Round: the device being answered stays lit (Claude, not Bob)
Found by the user: when Rosa or Elena had to choose, the ring dimmed everything but the keys, so the text the choice answers was greyed out.
- The dimming now leaves the whole device lit (Rosa's and Elena's phones, Walter's desk phone); the pulsing ring, without dimming, frames only the keys.
- Tips say read first, then choose: "Read the text, then tap YES (or STOP)", "Rosa's choice: read the text, then reply, or don't answer".
- Walked in a browser: Rosa's and Elena's enrolment, Rosa's check-in reply. No page errors.

### Round: Elena's call, second pass, and what happens at Rosa's door (Claude, not Bob)
Found by the user: the call screen had empty space and a small wave that stood still; the incoming call did not say whom it was for; after the call-back Elena jumped home, and "Rosa needs help" offered only people far away.
- Call screen: a call timer at the top right; the voice wave large in the middle, tall and moving while HeatCare speaks, a thin slowly breathing line when it is Elena's turn (no status words, as the user asked); captions light up sentence by sentence as they are said (said ones grey, coming ones keep their place); one ticker drives all of it, so a redraw changes nothing (this also fixes the wave stopping early).
- Incoming call: "Calling for Dana, about Rosa" (Dana pressed Ask), "About Rosa, Dana's mom" (the 30 minutes ran out), "Calling back about Rosa". The hint above the stage says why HeatCare calls (`elena_request`, new `elena_request_auto`). The relay line from Dana to Elena runs while it rings.
- Elena stays at Rosa's door after reporting 2 (she needs help) or 3 (no answer). For 3 the hint is `dana_door` ("Elena keeps knocking…").
- "Rosa needs help. Elena is with her.": the choices are "Elena calls 911" and "Dana calls her mom" (the pharmacy option is gone: someone is already at the door). "Elena calls 911" is a person's action (`elena call_911`): HeatCare sends nothing and the check-in stays open (PRD §5.9: HeatCare never calls 911). The stage shows red and blue light on Rosa's house, the scene line, and a result card ("Elena called 911 at …").
- Considered and left out: a welfare-check ending (it would need the same on Walter's street, and it is what the family does when nobody can reach her; HeatCare gets someone to the door long before that).
- Tests: 732 pass (2 new). Walked in a browser: request, auto call, call-back, needs help → 911 → Walter's street, no answer. No page errors.

### Round: story audit of every line, part 1 (Claude, not Bob)

All 25 storylines were walked in a browser the way a first-time viewer would (following the guide ring), judged against seven story rules, fixed, walked again, and then read by an independent reviewer. Engine, templates and PRD untouched.
- Build check: the page and the server carry the same build word (`STAGE_BUILD` in `scenario/data.py`, `BUILD` in `stage.js`). If they differ, a yellow banner says to restart; a missing text no longer stops the whole page (`part()`).
- "Dana knows" beat (`beat` in the session state, `BEATS`): before every confirmed-safe ending Dana's phone comes out with the good news and the viewer presses "Got it"; Dana's node on the relay line turns green. The same beat shows Dana's new alert before the card that asks who is left ("Elena says Mom needs help…", "No one answered the door…", Elena can't go, Elena never reported).
- The 911 scene has a drawn paper ambulance that drives in, with the red and blue light.
- Story conflicts fixed: the stage no longer turns to Walter's street while Elena's second call is pending; "until the AC is fixed" only when the AC broke (otherwise "Elena stays with Rosa for a while"); no "What if Elena had been able to go?" when she went; Walter's own answer (AC / needs help) is told as he gave it; Elena stays at the door when she never reports; Walter's missed 10:00 call is said; one passage card at a time, and a passage card hides an open device.
- After the independent review: reaching Mom after "she needs help" is "You reached Mom" / "Rosa isn't alone", never "OK"; the last card does not repeat the promise over an ending that is still open (`pitch_open`); a neighbor who said STOP is never promised to Dana (coming-up line, a reason under the greyed button, the hint on Monday, the what-if); a pharmacist who reached Rosa is said to have reached her (`open_follow_up`); a missed call-back is told as missed; "the text at 10:00 or the call at noon"; the island on Dana's phone leads with the latest news about Elena; one 911 sentence on the door card; US wording ("reached her", "couldn't confirm she was OK").
- The pharmacist's log keys are quiet while HeatCare is still trying Walter himself.
- Tests: 751 pass (19 new). Walked: all 25 lines twice at 1512x900, changed lines again after each fix. No page errors.

### Round: visual audit of every screen, part 2 (Claude, not Bob)

Every screen of the 25 lines was looked at in three window sizes (1512x900, 1280x720, 1920x1080) as a first-time viewer, a product manager and a visual designer.

- A passage card no longer lies over an open device: while a card shows, the devices and the guide ring step aside.
- The pharmacist's buttons stay grey until it is the pharmacy's turn.
- The guide ring no longer floods the window yellow when it changes from dimming to not dimming.
- At 1280x720 Dana's phone is no longer cut by the clock bar, the 911 scene card sits in the sky at the top right instead of over the ambulance, and the beat tip no longer lies across the turn button.
- The last card says "HeatCare keeps asking, and shows who still isn't confirmed." when someone is still unconfirmed.
- Windows narrower than about 1180 px are still not usable (stage shrinks to a thumbnail); left as a decision.
- 751 tests pass. Engine, templates and PRD untouched.

### Round: independent visual review (Claude, not Bob)

A reviewer who had not seen the earlier work looked at the screenshots of every line. What it found that was a bug is fixed; what was a design choice is listed for the owner and not built.

- The line where Elena said no at setup: Next event is no longer stuck on "waiting for Dana", Dana's phone says what happens after a call that got no answer, and the pharmacy tablet says "Daughter on file" (no neighbor).
- Elena's ringing phone: the ring frames both keys, and the tip says "Answer the call, or don't pick up".
- Next event is dim while the guide points somewhere else.
- Dana's dock says "Alert still open" while Rosa's alert is open (it said "Nothing new" in the 911 scene).
- The pharmacist's ring includes the line "After you call her, log what happened".
- The tip appears at its new place instead of flying across the screen; the second narration line no longer makes the stage jump.
- Walter's first call: the tip says HeatCare calls again at 12:00.
- Two lines walked with reduced motion. Final walk of all 25 lines: no findings. 751 tests pass. Engine, templates and PRD untouched.

### Round: the storyline of Dec 5 (flow chart v5), built on the stage (Claude, not Bob)

The owner reviewed the storyline as a flow chart and a copy sheet first, then said start. Everything new lives in the demo-session layer, the scenario texts and the two web apps. The escalation engine, the frozen templates, the PRD and .env are untouched.

- Setup asks "Does Elena have a key to Mom's home?" (default Yes). With a key, Elena's callback offers 1 and 2 only (key 3 is greyed, "Elena has a key."). HeatCare never asks anyone to use the key. "?nokey" in the stage address skips setup with No.
- Dana's first card has a third option, "She calls her mom first". No answer is logged once, the card comes back and that option is greyed. With no neighbor on file there is a card too, and no answer moves the clock on. Dana's phone only shows while a card or a "Got it" line is up.
- When the reason was the AC and Rosa is OK, Dana gets a referral card (portable AC loaner, a free ride via 211). The story goes on when she taps "I've arranged help".
- The pharmacy rung: "needs follow-up" gives Dana a referral card with the pharmacy's phone (ending 7). "Couldn't reach", "No action" or nothing logged for 30 minutes gives Dana a summary: the Mesa police number, found from Mom's address, and what to say. Dana decides whether to call (ending 8). Rosa's check-in stays open until someone sees her.
- Every number opens "Calling ... (simulated)". The demo never dials.
- Walter's street is its own Thursday: the clock goes back to 10:00 and his story is always played in full. His pharmacist has no "No action"; after a log the tablet asks what help was arranged, or shows the card for asking Mesa police, with "Try Walter again" once.
- The ending is two cards: who did what on each street, then the slogan alone: "AI didn't save Rosa. People did. AI made sure they knew."
- 35 lines walked in the browser by following the guide ring, plus taps off the ring. Stage build "2026-12-06h".

### Round: the review round of Dec 6 on the built stage (Claude, not Bob)

The owner walked the built stage and asked for these changes. Engine, frozen templates, PRD and .env are untouched.

- Every result card is a recap: a timeline of rows (time, face, who did what), no boxes; the row that settled it is heavier. The first closing card uses the same rows.
- The caption on the stage sits in the sky and says only what the picture cannot ("HeatCare never calls 911 itself.").
- Police ending: a paper police car drives in and stops where the ambulance stops (red and blue lights; the ambulance's are red and white). Dana's call is logged five minutes after the pharmacy's; "I've arranged help" also moves the clock five minutes.
- A simulated call to a number ends by itself after about three seconds; the guide says so and frames the phone.
- The front walls fold like an accordion into the front yard instead of lying across the street.
- Setup: the neighbor row and a demo note ("Elena is already chosen...") come before the key question.
- Passage cards dim the whole stage; the follow spot is small and bright on the person; a dark phone screen takes the status bar and home bar with it; Elena's name sign stands at the front left of her house.
- 36 lines walked in the browser by following the guide ring. Stage build "2026-12-06i".
