# HeatCare — UX and visual-design review (draft 1: storyboard)

**Date:** Dec 2, 2026 · **By:** Claude (not Bob) · **Build reviewed:** `main` at `632cafe`, Guided mode, provider `sample`
**Question:** Can a first-time judge, watching a ~3-minute video, say what HeatCare is, who it is for, what the AI does, what happens when Rosa can't be reached, and what the pharmacy sees?
**Decisions from the team (Dec 2):** the opening has to tell the background story on its own; from the demo onward, narration explains the flow. The video uses **Interactive mode**. Assume some judges have a medical or pharmacy background. Code freeze moves to **Dec 9**; any size of change is acceptable.

Status of this draft: storyboard, first findings, cold read and ranked fixes. Branches, 1280/820 widths and the Interactive mock-ups are not yet covered.
Evidence key: **[S]** seen on screen at 1920×1080 · **[D]** checked in the DOM · **[R]** reasoned, not verified.

## 1. Storyboard (1920×1080, the video frame)

Contact sheet: `HeatCare-storyboard-1920-20261202.png`. "Lands" means whether the screen gets the PRD takeaway across without narration.

| Step | Time | What the PRD says the viewer should take away | What the screen actually shows | Lands |
|---|---|---|---|---|
| Start | Mon 09:00 | Who these people are and why heat plus medicines is dangerous | "Press Next to start. Thirteen steps." Four empty or idle panels. No problem statement, no stakes | **No** |
| 1 | Mon 09:00 | Dana sets up, with her parent's permission | Permission checkbox and "Setup started" | Yes |
| 2 | Mon 09:00 | The AI reads six bottle photos and **refuses** a partly hidden name | A list of six names with 40 px thumbnails. The refusal card is the last item. The panel header is cut by the notch (scroll position) [S]. No capture moment | **Partly**: reads as a list, not as "AI read photos" |
| 3 | Mon 09:00 | Each medicine is matched to CDC guidance; Dana picks the refused one | Tier A cards with CDC sources (good). Sertraline (the one Dana picked) is scrolled out of view | Partly |
| 4 | Mon 09:02 | Four questions, Elena named, both opt in | About Mom table, both opt-in texts and YES replies | Yes |
| 5 | Tue 06:00 | Heat is building **and** 3 of Mom's medicines need care; plan arrives | Push: "Moderate heat in Mesa today (Level 2). Mom lives alone, so we're letting you know." No medicines, no plan link. PRD §7.2 item 10 has the medicine count and "Today's plan →" [S][D] | **Partly**: medicine link lost |
| 6 | Thu 06:00 | Today's plan for **this** household, which medicines and why, fluid limit respected | Three actions, including the fluid-limit one (good). The card does not say which medicines need care or why (PRD §7.2 item 11) | Partly |
| 7 | Thu 10:00 | Rosa gets a 1/2/3 text; Walter's first call rings out | Both shown. Elena's panel still shows Monday's opt-in text | Yes |
| 8 | Thu 10:07 | Rosa replies 2; 211 auto-reply; Dana gets an urgent alert with 3 buttons | Clear: red alert, three big buttons, 211 reply on Rosa's phone | **Yes** (strongest screen) |
| 9 | Thu 10:09 | One tap asks Elena; she says she can go | Elena's card glows and rings; Dana's button marked. Good | Yes |
| 10 | Thu 10:29 | **Climax:** Elena saw Mom, she's OK, alert closes | The payoff is one small green line inside a closed alert on Dana's phone. Rosa's side doesn't change. The eye is on Elena's card | **Partly**: the story's payoff is the smallest thing on screen |
| 11 | Thu 12:00 | Walter has no one; his pharmacy is the safety net | "Needs a person · nobody on file to ask · His pharmacy sees this." Good, but small | Partly |
| 12 | Thu 12:30 | Pharmacy sees only the exceptions; Walter shows up | Clean roster, 35/4/1, timelines, no medicines. Walter is one row among five; nothing ties it to the story just seen. No action for the pharmacist (Log outcome not built). Bottom quarter empty | Partly |
| 13 | Sun 06:00 | Heat eases; check-ins stop; plan expires; Walter unresolved | All shown as small chips | Yes, quietly |

## 2. First findings (story level)

1. **The opening tells no story.** [S] Nothing on screen says who Rosa is, why heat plus her medicines is dangerous, or that Dana is 1,400 miles away. The team wants the opening to carry this on its own, so it is a gap that has to be closed.
2. **The medicine story breaks after setup.** [S][D] The AI's work (steps 2–3) does not show up again. The Tuesday push doesn't mention medicines (it differs from PRD §7.2 item 10: `scenario/data.py` `LEVEL2_ALERT`). Thursday's plan doesn't list which medicines need care. A judge could leave thinking this is a check-in app with a medicine scanner bolted on.
3. **The AI moment isn't visible as AI.** [S] There are no photos being read, the thumbnails are tiny, and the refusal, which is the most original idea, is the last card in a scrolled list.
4. **The climax is the smallest element.** [S] "Elena saw Mom. She's OK." is one line of 13 px text.
5. **Layout gives space to the wrong panels.** [S] The center column (Elena, Walter) is the widest and is idle for steps 1–6; its lower third is empty. Dana's phone, where the AI happens, is the narrowest. Old content stays on screen (Elena's opt-in text through step 8).
6. **Pharmacy view: a pharmacist would ask "what do I do?"** [S][R] There is no action, and Walter, the person the story just showed, isn't highlighted.
7. **Hard-rule checks.**
   - Rule 6 (level as number and word): the forecast strip shows "L3" only [S]. The header pill is correct.
   - Rule 5 (safety sentence on screens with medicine information): missing on the step 2 recognition screen [D]. It is present from step 3 on. This is debatable, because step 2 shows names only.
   - Rules 3 and 4: the sample badge and Simulated labels appear on every panel.
8. **Readability in a recording.** [S] Step caption, forecast labels, "SIMULATED" tags and Walter's chips are 11–13 px at 1920. They will blur in a compressed 1080p video.

Checked and fine: no console errors and no horizontal overflow at 1920 and 390 [D]; the 390 px layout stacks and keeps the controls visible [S].

## 3. Cold read (Dec 2)

**Setup.** A separate agent saw only the 14 frames at 1920×1080: no PRD, no code, no sound. It played a first-time judge. Phase A looked at the opening frame alone; Phase B went frame by frame; Phase C answered eight fixed questions.

**Results against the falsification conditions set before the test:**

| Condition (story fails if…) | Result |
|---|---|
| It calls HeatCare a weather or chat app | **Passed.** "A heat-wave check-in system for older people who live alone", with all four roles named |
| It misses that the AI reads labels and refuses hidden names | **Passed on the facts, failed on the value.** It saw the refusal (frame 02), but concluded "the AI is a convenience at setup, not the core"; the CDC matching "looks like a lookup". The "AI: sample results" badge made it doubt the AI works |
| It can't say how Elena and the pharmacy come in | **Elena: passed.** It walked the chain correctly. **Pharmacy: failed.** "I could not tell what the pharmacist is supposed to do… this undercuts the safety-net story" |
| Opening frame alone | Confidence 3/5. "No statistic, no consequence and no human stake." The most prominent sentence is the "simulated" disclaimer |
| Overall | **3/5.** The Rosa → Dana → Elena chain reads without sound. The AI looks thin, the pharmacy is passive, and the story ends on Walter "Unresolved" |

**New findings the storyboard review missed:**
- **N1 Rosa's story has a loose end.** Her AC is broken, yet the story closes on "She's OK". Nothing follows up, and her phone gets nothing after Elena's visit. Her pharmacy row says "Confirmed" next to "replied 2".
- **N2 The ending has no hero.** Walter and Gloria are left unresolved and nobody acts. The darkest beat is the last one.
- **N3 Too many "Simulated" labels** make the whole demo look like a mock-up and undermine trust in the AI. Rule 4 still requires them, so the fix is visual (one consistent quiet style plus one global note), not removing them.
- **N4 Jargon.** HeatRisk and L1–L4 are not explained until the last frame. "Tier A", "CDC-DIU" and "CDC-ACE + CDC-COMBO" read as internal codes.
- **N5 Count mismatch.** The header says "4 match the guidance" but only 3 cards are visible. The medicine Dana picked (sertraline) never appears on screen.
- **N6 Frames 09 and 10 look almost identical.**
- **N7 Friday (Level 4, the worst day) is skipped.** This can be covered by narration.
- **N8 Questions a judge would ask.** "Why ask the neighbor before calling Mom?" (Call Mom is greyed out). "Is the 211 free ride real in Mesa?" "Does 'just say yes' mean speech recognition?"

## 4. Ranked fixes (after the cold read)

Ranked by judge impact ÷ cost. **IM** = fold into the Interactive-mode build. **BE** = needs back-end wording or logic, plus tests.

| # | Fix | Why (evidence) | Size | Where |
|---|---|---|---|---|
| 1 | **Opening story screen:** Mesa 113°F, Rosa 78 alone with heat-sensitive medicines, Dana 1,400 miles away, pitch line; the disclaimer moves to a quiet footer | Finding 1; cold read A (3/5, "no human stake") | L | IM |
| 2 | **Make the AI's value visible after setup:** the push and the plan name Rosa's medicines and why ("furosemide → fluid loss; doctor's 1.5 L limit, so no 'drink more'"); show what the AI did against what the rules did | Finding 2; cold read C2 ("convenience, not the core") | M–L | BE wording + front end |
| 3 | **Give the ending a hero:** the pharmacist acts on Walter (log outcome, e.g. calls him and logs "Reached — OK", or sends someone); the roster makes "these 5 need you" the headline | Finding 6; cold read C4, N2 | L | BE (log-outcome event) + IM |
| 4 | **Close Rosa's loop:** a resolution beat after Elena (timeline across the stage; the AC problem routed to the 211 cooling-center ride or a follow-up); pharmacy status wording "Confirmed OK by local contact" | Finding 4; N1 | M | IM + BE wording |
| 5 | **Focus layout:** the active actor is large and the rest dimmed; Elena and Walter compact until used; Dana's phone scrolls to the newest item | Finding 5; N6; frames 08–13 stack | L | IM |
| 6 | **Honesty labels, one quiet system:** a single global "Simulated demo" note plus small consistent tags; the AI badge stays visible but is not alarming | N3; rules 3–4 kept | S–M | front end |
| 7 | **Plain language and type scale:** explain HeatRisk once ("NWS HeatRisk, Level 3 of 4 · Major"); hide CDC codes behind "Source: CDC"; body text at least 16 px at 1920 | Findings 7–8; N4 | M | front end + BE wording |
| 8 | **AI recognition as a visual moment:** large photos, a reading animation, the refusal as a hero card; show the picked sertraline | Finding 3; N5 | M | IM; needs the D1–D6 photos |
| 9 | Small fixes: header under the notch, safety sentence on step 2, "4 match" count, Elena's stale text, forecast-strip words | Findings 7, 9; N5 | S | front end |

Left to narration: Friday skipped (N7), why Elena rather than calling Mom (N8; the narration can say Dana is in a meeting or that Rosa didn't pick up), the 211 ride (check the source before the video claims it).

## 5. Decisions (the team, Dec 2)

1. **Ending:** the pharmacist calls Walter. The engine already supports this: rows 25 and 26 handle the `pharmacist_log` event, outcome "ok" closes the episode as CONFIRMED by pharmacist. **No M0 change.** It does change PRD §11.1 step 13 ("Walter… Unresolved") and the §11.4 roster counts, and needs the user's approval to edit the PRD. Constraint from PRD §5.6: the pharmacist *chooses* to follow up; nothing is assigned, and the narration must not say "the pharmacy will call".
2. **Rosa's AC:** after Elena knocks, she helps Rosa get to a cooling center. The engine has no state for this: Elena's callback keys are 1 OK / 2 needs help / 3 no answer. **Option A chosen:** no engine or template change; a simulated scene card on the stage shows a person's action (Elena helps Rosa get a 211 ride), and the narration carries it.
3. **"Why ask Elena before calling Mom":** left to narration.
4. **PRD revision 0.8.2 approved and applied** (§0.5, §11.1 steps 10, 12, 13, §11.4): the pharmacist calls Walter and logs "Reached — OK" (36 / 3 / 1); the cooling-center scene card.
5. **Interactive mode:** the Dec 2 direction is approved (stage, Dana's app with tabs, simulated clock), plus a focus system: the active actor is enlarged and the others are dimmed. A full redesign is allowed if it looks better.
6. **Visual style:** keep the dark night-sky stage; change the type scale and information hierarchy only.
7. **Dana's app in the video:** the Xcode iOS Simulator.
8. **Fallback:** if Interactive mode does not run, record the video with Guided mode plus the fixes in §4.
9. **"Simulated" labels:** keep a small label on every simulated element (rule 4), in one quieter, consistent style.
10. **Public demo for judges:** wanted; done later, sample provider only.
11. **watsonx results file (CLAUDE.md blocker 2):** closed, no longer needed; the team switches the provider if it wants it.

## 6. Not yet covered

- Interactive-mode mock-ups (Dec 2): the images are in another chat and were not viewed here; only their description was.
- Branches (reply 1/3/unclear/no reply, "I reached her", Walter answers).
- Widths 1280 and 820.
- Whether the M0 engine already has a pharmacist "log outcome" event (needed for fix 3).
