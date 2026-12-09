# HeatCare escalation benchmark (Dec 7, 2026)

**Question:** an older adult living alone does not answer on a heat day. How fast does a real person (family, neighbor, pharmacist) find out, and does someone get to her door?

**Method.** `eval/escalation_sim.py` drives the unchanged escalation engine (`escalation/engine.py`, built by IBM Bob) through 76,000 synthetic heat days: 7 reply patterns x 4 contact setups x 2,000 runs, plus a mixed population of 20,000. Ground truth is planted for every person (for example "on the floor, cannot reach the phone" or "fine, just out"). When HeatCare alerts someone, and whom it alerts, comes from the engine. How fast people react is an assumption, listed in the results file. Seed 7; re-run with `python eval/escalation_sim.py`. Results: `eval/results/2026-12-07_escalation_sim.json`.

**Baselines.** *Alert only*: a heat alert, then nothing. No person is ever told she did not answer, so the number is zero by design, not by measurement. *One family alert*: one alert to family at 12:00 (or at once if she asks for help), with no timer, no neighbor and no pharmacy. It uses the same family behavior as the HeatCare run. Both arms count only contacts the system arranges. A family member's own calls are left out of both.

## Headline: she never replies (cannot reach the phone)

| Who is on file | First alert to a person (engine) | A person knows within 3 h | Someone at her door the same day | One family alert: knows within 3 h / at the door |
|---|---|---|---|---|
| Family + neighbor | 120 min (12:00) | **99%** | **70%** (median 2 h 43 min) | 90% / 0% |
| Neighbor only | 122 min | **93%** | **72%** (median 2 h 24 min) | 0% / 0% |
| Family only | 120 min | 90% | 0% | 90% / 0% |
| Landline, pharmacy only | pinned at 12:02 | 0% (70% within 4 h, at the 14:00 pharmacy check) | 0% | 0% / 0% |

Clock: minutes after the 10:00 check-in. In the mixed population, 97% of people who really needed help had a person aware of it within 4 hours (one family alert: 71%; alert only: 0%).

**HeatCare called 911 or any agency: 0 times in 76,000 days.** Instead, HeatCare told a person to call 911 themselves (the older adult in an auto-reply, or the neighbor at the door).

## What this does not show (say it plainly)

- **The first alert comes at 12:00 by design.** The engine gives her two hours to reply and makes one call at 12:00 before it alerts anyone. A shorter wait is a product setting, not a measured result.
- **With family only, HeatCare is about as fast as one family alert.** The gain comes from the neighbor and pharmacy rungs, and from getting a person to the door.
- **Landline with no contacts** depends on the pharmacist opening the view. The engine arranges no door visit there; a welfare check requested by the pharmacist is outside the engine.
- **Cost to neighbors:** about 3 door visits per 100 people per heat day go to someone who turned out to be fine.
- **This is a simulation.** Reaction times and population shares are assumptions, not field data.

## AI cost per person per heat day

The check-in and escalation steps make **no AI call**: every message is a fixed template. On a heat day the only model call per person is the daily plan (AI-3). One live plan call on Dec 7 used 492 input and 73 output tokens. At the model's list price ($0.30 per million input tokens, $2.50 per million output tokens), that is **$0.00033 per person per heat day**, or about 3 cents for 100 people. The app's deliberately high estimate puts it at $0.00093. Setup runs once: the label reading uses two calls per bottle, and the medicine explanation call costs $0.00055 (Dec 7 `cost` file in `eval/results/`).

## Label reading (1,200 labels, Dec 8)

With a second opinion, the label-reading model named **777 of 840 readable labels (92.5%)**. A plain dictionary lookup named 336 (40%), and 0 of the 504 brand-name or misspelled labels, where the AI named 441. On the 360 labels with a hidden or blurred name, the AI refused 358 and filled in the hidden part on 2 (in both, the visible part is itself a real medicine name; neither changes the heat warning). Details: `eval/AI-EVIDENCE.md`. The small Dec 7 run (19 of 19 readable, 7 of 7 refused) is kept in `eval/results/`.
