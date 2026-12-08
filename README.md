# HeatCare

HeatCare helps a family make sure an older adult who lives alone is checked on during a dangerous heat day.

A caregiver photographs the parent's medicine labels once. On heat-risk days HeatCare explains which medicines raise the risk, sends the parent a simple check-in, and, if there is no clear "I'm OK", works through a ladder of people: the caregiver, a trusted neighbor, and the pharmacy. HeatCare never calls 911 or the police itself; it tells a person when to call and what to say.

This repository holds the working demo: an interactive paper "stage" that plays the story of Rosa (78, Mesa, Arizona), her daughter Dana in Chicago, her neighbor Elena, and a second resident, Walter, whom only the pharmacy knows.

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
