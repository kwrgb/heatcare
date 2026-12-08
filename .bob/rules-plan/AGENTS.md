# AGENTS.md — Plan mode

This file provides guidance to agents creating plans for this repository.

## Architectural constraints that must be reflected in every plan

- **Escalation engine is stateless at the function boundary.** `step(episode, event)` accepts a full episode snapshot and returns a new one plus actions. The browser or scenario engine owns state; the function never does. Plans that give the engine a database connection or a timer break this invariant.
- **Provider interface is a seam, not an abstraction.** Both `watsonx` and `sample` must implement the same interface so the app works with zero credentials (sample) or with a live key (watsonx). Every plan that touches AI must route through this interface.
- **Hard gate at M1:** the evaluation runner (E8) must pass before any front-end work starts. Plan M1 around this gate; do not build UI that depends on `recognize` until the gate is green.
- **State table rows = test cases.** §8.3 has 31 rows (including 8a, 21a, 23a, 27a). Every plan for `escalation/` must include one pytest parametrize entry per row, one per guardrail G1–G9, and one per privacy template combination (E9, E10).
- **Templates are fixed literals.** No plan may include a step that generates, rewrites or selects message text for the older adult or local contact. Only `{who}` and `{reason}` are filled at runtime.
- **No path to CONFIRMED without a person.** Any plan step that closes an episode must name which person closes it (elder reply 1, caregiver tap, pharmacist log, local contact callback press 1). Automated timeouts can never close an episode as OK.
- **Front end constraint:** no bundler, no npm install, no build step. Plans for `web/` must stay within plain HTML/CSS/JS served by FastAPI's `StaticFiles`.
- **`docs/GUESSES.md` is part of every deliverable.** Each plan must include a step to record any assumption the spec does not answer. The plan is not done until the guess is documented.
- **Milestone ordering is fixed:** M0 (no model) → M1 (label reading + hard gate) → M2 (matching + plan) → M3 (front end + scenario) → M4 (pharmacy view) → M5 (end-to-end + README + hosting).
- **The `GET /api/scenario` endpoint** provides all fixed demo data (people, forecast, medicines, roster, templates) to the browser. Plans for M3 must route scenario data through this endpoint, not hard-coded in JS.
- **`POST /api/escalation/step` is stateless by design.** The browser sends the full episode + event; the server returns the new episode + actions. No session state lives on the server. Plans must not introduce server-side episode storage.
