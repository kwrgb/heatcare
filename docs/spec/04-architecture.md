<!-- Extracted word for word from HeatCare PRD v0.8, section 14. If this file and the PRD ever differ, the PRD wins. -->

## 14. Architecture and deployment

### 14.1 Hackathon build

```
heatcare/
  api/            backend service: three AI endpoints and a health check
  api/providers/  one interface, two implementations: watsonx and sample
  rules/          deterministic safety checks and the combination rule (no model)
  escalation/     step(episode, event) -> (episode, actions); the §8.3 table as data;
                  constants, templates and the privacy check (no model, no I/O)   [new]
  library/        guidance.json (§9.3)
  scenario/       fixed forecast, people, roster, the 13 steps and their branches
  web/            caregiver app, older adult's phone, Elena's call card,
                  pharmacy view, demo controls
  eval/           label test set, expected answers, runner, results
  tests/          unit tests for rules/ and escalation/; end-to-end test of the 13 steps
  bob-logs/       exported IBM Bob task histories
```

- **Backend:** Python with FastAPI is the default suggestion. Endpoints: `POST /api/recognize`, `POST /api/explain`, `POST /api/plan`, `GET /api/health`.
- **Escalation engine:** table-driven and pure. The scenario engine feeds it events in order; the front end renders the returned actions as simulated texts and calls. The caregiver app, Elena's call card and the pharmacy view all read the same episode, so one confirmation updates every view.
- **Honest status:** every AI response carries `source`. The interface shows it at all times.
- **Secrets:** model keys come from environment variables and are never committed.
- **No real personal data is stored.** A reset restores the scenario.

### 14.2 Deployment

| Item | Decision |
|---|---|
| Environments | Local (sample provider, no keys needed) and one hosted demo (watsonx provider with sample fallback) |
| Configuration | Provider choice, model IDs and credentials through environment variables; the README lists them |
| Hosting | Optional; still open (D3). Any host that serves a static front end and a small Python API. An IBM Cloud option would keep the stack on IBM technology; availability and cost for the team are not yet checked |
| Health | `GET /api/health` reports the provider in use and whether a live call succeeded |
| Before recording | Open the demo (hosted, or local if hosting was skipped), confirm the badge reads `AI: live`, run the 13 steps once |
| If the model fails | The demo keeps working on sample results and says so. Sample output is never recorded as if it were live |
| Judge access | Plan: a public repository; a hosted demo only if time allows. Whatever is linked must keep working through the end of judging on December 18 |

### 14.3 Production design (T3, slides only)

What changes when the simulation becomes real. It is not built here.

- A telephony and SMS provider behind one small service that alone holds its credentials and verifies every incoming webhook.
- Events on a message bus with at-least-once delivery; the engine is specified to be idempotent (row 29).
- Every wait (12:00 retry, 30-minute timeout, 10-minute retry, 20-minute callback) as a scheduled task, not a sleeping process.
- A forecast job that groups enrolled homes by area and reads NWS HeatRisk a few times a day.
- A watchdog (G11) and a global stop switch (G10).
- Keypad answers only, so no call audio needs to be stored.
