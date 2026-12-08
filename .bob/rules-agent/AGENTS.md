# AGENTS.md — Agent (coding) mode

This file provides guidance to agents when writing or modifying code in this repository.

## Non-negotiable implementation rules

- **Never replace the escalation state table with `if`/`elif` chains.** The table in `docs/spec/01-escalation.md` §8.3 is data; build it as a list of row objects and drive `step()` from it. Each row maps directly to one pytest parametrize case.
- **`step(episode, event) → (episode, actions)` must be side-effect free.** No I/O, no logging, no network calls inside the function. The caller executes the returned actions.
- **Provider interface is mandatory.** All three AI endpoints (`recognize`, `explain`, `plan`) must call through the interface. Direct model SDK calls anywhere else in the codebase violate rule 8.
- **`source` field must propagate.** Every object the AI layer returns must carry `"source": "live"` or `"source": "sample"`. Do not strip or ignore it at any layer.
- **Program checks override model output.** After `recognize`: force `standard_name = null` if `guessed` or `unreadable` is true. After `explain`: verify every returned library ID exists. After `plan`: run the safety check (§9.4); on failure substitute the sample.
- **Combination rule is code, not a prompt.** When a diuretic is confirmed, raise any ACE inhibitor or ARB to tier A and tag it `CDC-COMBO` in the program, never ask the model to do it.
- **Templates are literals, not f-strings.** The messages in §8.5 have only two placeholders: `{who}` and `{reason}`. Every other word must match the spec exactly. Changing a word triggers re-running the privacy tests (E10).
- **Privacy check runs on every message to a local contact.** Mask both first names before the check. The check must catch medical vocabulary and any medicine/class name on file. See §8.6 for the full word list.
- **Safety check rejects strings ≥ 220 chars or containing banned phrases.** The banned-when-fluid-limit phrases are a second list that only activates when the person has a fluid limit. See §9.4.
- **`docs/GUESSES.md` is the escape hatch.** When the spec is silent, write your assumption there and report it in the task summary. Do not decide silently.
- **Run `pytest` after every step.** Fix the code, not the test, unless the test contradicts the spec. Do not mark a task done while any test is red.
- **Secrets from env vars only.** Never hardcode a model key. The `.env.example` file lists the variable names.
- **Front end has no build step.** Plain HTML/CSS/JS in `web/`. Served as static files by FastAPI. No bundler, no npm.
