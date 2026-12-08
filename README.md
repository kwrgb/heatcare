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
  <img src="docs/assets/stage-tour.gif" alt="A tour of the demo: Dana gets a heat alert, Rosa's pharmacist approves heat notes drafted by AI, Rosa reports that her AC isn't working, HeatCare asks the neighbor Elena to knock, and Rosa gets a free ride to a cooling center." width="820">
</p>

HeatCare helps a family make sure an older adult who lives alone is checked on during a dangerous heat day.

A caregiver photographs the parent's medicine labels once. On heat-risk days HeatCare explains which medicines raise the risk, sends the parent a simple check-in, and, if there is no clear "I'm OK", works through a ladder of people: the caregiver, a trusted neighbor, and the pharmacy. HeatCare never calls 911 or the police itself; it tells a person when to call and what to say.

This repository holds the working demo: an interactive paper "stage" that plays the story of Rosa (78, Mesa, Arizona), her daughter Dana in Chicago, her neighbor Elena, and a second resident, Walter, whom only the pharmacy knows.

## What the numbers say

| | HeatCare | Without it |
|---|---|---|
| Medicine labels read correctly (19 readable test labels) | **19 / 19** | 9 / 19 with a dictionary lookup |
| Hidden or blurred names the AI filled in by guessing | **0** (abstained on 7 of 7) | |
| She never answers: a person knows within 3 hours (family and neighbor on file) | **99%** | 90% with one family alert |
| She never answers: someone at her door the same day | **70%** | 0% with one family alert |
| Times HeatCare itself called 911 or the police (76,000 simulated days) | **0** | |
| AI cost per person per heat day | **$0.00033** | |

Simulation, not field data: method, assumptions and limits are in [`eval/ESCALATION-BENCHMARK.md`](eval/ESCALATION-BENCHMARK.md).

## Every ending is a person

<p>
  <img src="docs/storyline/img/e01-rosa-self.jpg" alt="Rosa answers the check-in herself" width="32%">
  <img src="docs/storyline/img/e07-rosa-cooling-center.jpg" alt="Rosa gets a free ride to a cooling center" width="32%">
  <img src="docs/storyline/img/ending-911.jpg" alt="Elena calls 911 and paramedics arrive" width="32%">
</p>

The story has 15 endings across two streets, the same count the demo keeps as you play. The [storyline map](https://kwrgb.github.io/heatcare/storyline/) shows each one, the path that leads there, and what HeatCare did along the way. All people, places, phone numbers and medicines are simulated. Illustrations made with Google Cloud.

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

`HEATCARE_PROVIDER=sample` uses handwritten sample results, so no AI key is needed and nothing is sent to a model. To use a live model, copy `.env.example` to `.env`, fill in a key (Cloud, a second vendor or watsonx.ai) and set the provider. Never commit `.env`.

## How it is built

- `escalation/`: the escalation engine. A state table kept as data, a side-effect-free `step(episode, event)`, message templates, and a privacy check on every message to a neighbor.
- `api/`: FastAPI app. Medicine label reading (`/api/recognize`), explanations and the heat-day plan (`/api/explain`, `/api/plan`), and the interactive demo session (`/api/demo/*`). Every model answer passes program checks before it is shown.
- `web/`: plain HTML, CSS and JavaScript, no build step. `web/stage/` is the interactive stage, `web/app/` is the caregiver's phone app.
- `eval/`: label-reading evaluation with a dictionary baseline. Results are in `eval/results/`.
- `tests/`: pytest suite (run `pytest`).

## How we used IBM Bob

IBM Bob planned every milestone and built the core escalation engine:

- `AGENTS.md` and `.bob/`: project rules Bob wrote with `/init`.
- `prompts/`: the prompts we gave Bob, one plan and one build prompt per milestone.
- `docs/plans/`: Bob's plans. Each plan was reviewed, and Bob's open questions were decided in `docs/GUESSES.md` before any build.
- `escalation/` and its tests: built by Bob in Agent mode, including two test-first bug fixes.

Later milestones (the API layer, the providers and the interactive front end) were built from Bob's plans with Claude.

## Deploy

`Dockerfile` and `deploy-cloudrun.command` deploy the demo to Google Cloud Run on the sample provider, with one demo session per visitor (`HEATCARE_SESSIONS=visitor`). No key goes into the image.

## License

MIT. See `LICENSE`.
