<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/assets/brand/logo-dark.svg">
    <img src="web/assets/brand/logo-light.svg" alt="HeatCare" width="320">
  </picture>
</p>

<p align="center"><b>AI doesn't knock on the door. People do.<br>HeatCare makes sure someone knows to knock.</b></p>

<p align="center">
  <a href="https://heatcare-95791861116.us-central1.run.app/stage/"><b>▶ Try the live demo</b></a>
  &nbsp;·&nbsp;
  <a href="https://kwrgb.github.io/heatcare/storyline/"><b>Every path through the story</b></a>
</p>

<p align="center">
  <a href="https://heatcare-95791861116.us-central1.run.app/stage/"><img src="docs/assets/cover.jpg" alt="Thursday, 116°F. Rosa, 78, lives alone in Mesa. Her daughter is 1,400 miles away. What if Rosa doesn't answer? Who will knock? Click to play the demo." width="820"></a>
</p>
HeatCare helps a family make sure an older adult who lives alone is checked on during a dangerous heat day.

A caregiver photographs the parent's medicine labels once. On heat-risk days HeatCare explains which medicines raise the risk, sends the parent a simple check-in, and, if there is no clear "I'm OK", works through a ladder of people: the caregiver, a trusted neighbor, and the pharmacy. HeatCare never calls 911 or the police itself; it tells a person when to call and what to say.

This repository holds the working demo: an interactive paper "stage" that plays the story of Rosa (78, Mesa, Arizona), her daughter Dana in Chicago, her neighbor Elena, and a second resident, Walter, whom only the pharmacy knows.

## Why it matters

<p align="center">
  <img src="docs/assets/impact-v5.jpg" alt="88% to 70%: of people who died of heat indoors in Maricopa County in 2024, 88% had an AC, and 70% of those ACs were not working. 85%: of US adults 60 and older take at least one prescription medicine; common ones, like water pills, make heat more dangerous. 70% vs 0%: when she can't answer and a neighbor is on file, someone reaches her door the same day 70% of the time with HeatCare, 0% with one family alert. $1: of AI checks on 3,000 older adults for one heat day; escalation itself uses no AI." width="820">
</p>

Sources: [Maricopa County Public Health, 2024 heat deaths](https://www.maricopa.gov/CivicAlerts.aspx?AID=3222) · [CDC NCHS Data Brief 334](https://www.cdc.gov/nchs/products/databriefs/db334.htm) · [CDC Heat and Medications](https://www.cdc.gov/heat-health/hcp/clinical-guidance/heat-and-medications-guidance-for-clinicians.html) · 70% vs 0% from 76,000 simulated heat days on the real escalation engine, for an older adult with family and a neighbor on file (simulation, not field data: method and limits in [`eval/ESCALATION-BENCHMARK.md`](eval/ESCALATION-BENCHMARK.md)) · $1 for 3,000 people = measured live cost of $0.00033 per person per heat day (1 ÷ 0.00033 ≈ 3,030).

## Where AI works, and the proof

**AI reads the medicines, rules rank, the pharmacist decides.** HeatCare calls a model in three places only: reading a label, matching a medicine to its CDC heat-risk class, and writing the daily plan. Check-ins, escalation and the order of the pharmacy list are fixed rules with no model call.

| | Result | Baseline |
|---|---|---|
| Medicine labels read correctly (840 readable of 1,200 synthetic labels) | **92.5%** | dictionary lookup 40% |
| Brand names and misspellings | **441 of 504** | 0 of 504 |
| Hidden or blurred names left for the caregiver | **358 of 360** (2 filled in; in both the visible part is a real medicine name) | |
| Medicines matched to the right CDC class | **20 of 20** | |
| Pharmacy list, first 10 calls: serious cases reached (simulation) | **29%** | first-come queue 24%, unsorted 14% |

Every number, its method and its limits: [`eval/AI-EVIDENCE.md`](eval/AI-EVIDENCE.md).

## Every ending is a person

<p>
  <img src="docs/storyline/img/e01-rosa-self.jpg" alt="Rosa answers the check-in herself" width="32%">
  <img src="docs/storyline/img/e07-rosa-cooling-center.jpg" alt="Rosa gets a free ride to a cooling center" width="32%">
  <img src="docs/storyline/img/ending-911.jpg" alt="Elena calls 911 and paramedics arrive" width="32%">
</p>

The story has 15 endings across two streets, the same count the demo keeps as you play. The [storyline map](https://kwrgb.github.io/heatcare/storyline/) shows every fork in the story and what HeatCare does at each one. Three endings are open there; the rest stay sealed until you play them. All people, places, phone numbers and medicines are simulated.

## Try it

- **Online:** https://heatcare-95791861116.us-central1.run.app/stage/ (use a laptop or desktop window at least 1280 pixels wide)
- **On your computer** (Python 3.11 or newer):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
HEATCARE_PROVIDER=sample uvicorn api.main:app --port 8000
```

Then open http://127.0.0.1:8000/stage/. Use a window at least 1280 pixels wide.

`HEATCARE_PROVIDER=sample` uses handwritten sample results, so no AI key is needed and nothing is sent to a model. To use a live model, copy `.env.example` to `.env`, fill in a key for one of the supported providers and set the provider. Never commit `.env`.

## How it is built

- `escalation/`: the escalation engine. A state table kept as data, a side-effect-free `step(episode, event)`, message templates, and a privacy check on every message to a neighbor.
- `api/`: FastAPI app. Medicine label reading (`/api/recognize`), explanations and the heat-day plan (`/api/explain`, `/api/plan`), and the interactive demo session (`/api/demo/*`). Every model answer passes program checks before it is shown.
- `web/`: plain HTML, CSS and JavaScript, no build step. `web/stage/` is the interactive stage, `web/app/` is the caregiver's phone app.
- `eval/`: label-reading evaluation with a dictionary baseline. Results are in `eval/results/`.
- `tests/`: pytest suite (run `pytest`).
- `docs/`: dated planning documents from the build (specs, plans, reviews). Some numbers there predate the final demo; the demo's current story and numbers are in `scenario/data.py`.

## How we used IBM Bob

IBM Bob planned the project and built its core, the escalation engine. Claude Code then built the rest from Bob's plans.

- `AGENTS.md` and `.bob/`: project rules Bob wrote with `/init`.
- `docs/plans/`: Bob's plans for all six milestones (M0 to M5). Each plan was reviewed, and Bob's open questions were decided in `docs/GUESSES.md` before any build.
- `escalation/` and its tests: built by Bob in Agent mode, including two test-first bug fixes.
- `prompts/`: what we pasted into Bob and into Claude Code. Bob ran 8 of them: the setup, the M0, M1 and M2 plans, one combined plan for M3 to M5 (`M3-M5-plan.md`, which replaced the separate M3, M4 and M5 plan prompts), the M0 build and two M0 fixes. The M1 to M5 build prompts were run in Claude Code from Bob's plans, as the top of each file says. `M0-plan-fixes.md` is our review of Bob's first plan, not a prompt.

Claude Code built the API layer, the AI providers and the interactive front end on top of Bob's engine, without rewriting it. Every Bob session, with what we corrected, is logged in [`bob-logs/LOG.md`](bob-logs/LOG.md).

## Deploy

`Dockerfile` and `deploy-cloudrun.command` deploy the demo to Google Cloud Run on the sample provider, with one demo session per visitor (`HEATCARE_SESSIONS=visitor`). No key goes into the image.

## License

MIT. See `LICENSE`.
