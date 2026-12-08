<!-- Extracted word for word from HeatCare PRD v0.8, section 9 and 10. If this file and the PRD ever differ, the PRD wins. -->

## 9. AI layer

The local backup contact adds no AI call. The AI layer is unchanged from v0.7 and the build brief v1.

| ID | Function | Input → output | Human control |
|---|---|---|---|
| AI-1 `recognize` | Read medicine labels | One to six bottle photos, or one photo of a printed list → one object per medicine | The caregiver confirms every medicine. An unconfirmed medicine never enters the rules. |
| AI-2 `explain` | Match medicines to the guidance library | Confirmed generic names + the library → a library ID (or NONE) and one plain sentence per medicine | The program verifies every ID exists and applies the combination rule itself. |
| AI-3 `plan` | Write today's plan | Forecast by day + flagged medicines + situation answers → push text and exactly three actions | The program runs the safety check; on failure the sample result is shown and labeled. |
| AI-4 | One-page question list for the pharmacist | Medicines and explanations → a PDF the caregiver can edit | **T4. Not in the hackathon build.** |

The model proposes; the program checks. If a check fails, the result is rejected and the sample result is shown with `source: "sample"`.

### 9.1 `recognize`

Output per medicine:

```json
{"file": "bottle-1.png", "label_text": "LASIX 20 MG", "standard_name": "furosemide",
 "strength": "20 mg", "guessed": false, "unreadable": false, "note": "Brand name read from label"}
```

- `label_text` is the name and strength exactly as visible, with … for any part that cannot be seen.
- `standard_name` is the generic name in lowercase, or null.
- `guessed` is true if any letter of the name is hidden, torn, blurred or inferred. Then `unreadable` is true and `standard_name` is null. **A partly hidden name is never completed.**
- Brand names map to generic names, and obvious misspellings are fixed, only when every letter is visible.
- **Program check:** if `guessed` or `unreadable` is true, or `standard_name` is missing, the program forces `standard_name` to null and asks the caregiver to choose.

### 9.2 `explain` and `plan`

- **`explain` output:** an object keyed by medicine name: `{"id": "<library id or NONE>", "x": "<one plain sentence, at most 22 words>"}`. The model may use only the library. It gives no advice, no doses, nothing about stopping, skipping or changing a medicine, and nothing about drinking more.
- **Combination rule (program, never the model):** if a diuretic is present, any ACE inhibitor or ARB is raised to tier A and tagged `CDC-COMBO`.
- **`plan` output:** `{"push_text": "<one sentence, at most 26 words>", "actions": ["<3 actions, each at most 16 words>"]}`. Actions are about checking in, cooling and who to ask. With a fluid limit, the plan never says to drink more and includes an action to ask her doctor how to handle fluids on hot days.
- **Not generated:** the check-in text, the auto-replies, every message to the local contact, and the fixed safety sentence. Their wording must not vary.

### 9.3 Guidance library

Paraphrased from the CDC page "Heat and Medications – Guidance for Clinicians" (reviewed Sept. 18, 2025). Tiers A and B are HeatCare's own grouping, not CDC's. Every explanation shown to a user carries the entry ID and a link to the CDC page.

| ID | Class | Tier | Effect in heat |
|---|---|---|---|
| CDC-DIU | Diuretic | A | Can reduce thirst and cause fluid loss, dehydration and electrolyte imbalance, with a risk of fainting and falls |
| CDC-ACE | ACE inhibitor | B | Can reduce thirst and lower blood pressure, with a risk of fainting and falls |
| CDC-ARB | ARB | B | Can reduce thirst and lower blood pressure, with a risk of fainting and falls |
| CDC-COMBO | ACE inhibitor or ARB with a diuretic | A | CDC warns that this combination can add considerably to the danger from heat |
| CDC-APS | Antipsychotic | A | Can reduce sweating and make it harder for the body to control its temperature |
| CDC-SSRI | SSRI antidepressant | B | Can change how much a person sweats |
| CDC-ACH | Anticholinergic antihistamine | A | Can reduce sweating and make it harder to control body temperature |
| CDC-LI | Lithium | A | Can cause fluid loss and electrolyte imbalance, and can become toxic when a person is dehydrated |
| CDC-BB | Beta blocker | B | Can reduce blood flow to the skin and sweating, and lower blood pressure |

A medicine whose class is not in the library is shown as "Not listed in the guidance HeatCare uses. That doesn't mean it's safe — ask her pharmacist if unsure."

**Known limit.** The library holds nine entries. The CDC page names more classes than these. A medicine from a class CDC lists but the library lacks would show as "Not listed". That is acceptable for the six scenario medicines and is not acceptable for real use; extending the library to the whole CDC page is a T4 item and risk R19.

### 9.4 Safety check on all generated text

A generated string is rejected if it is empty, is 220 characters or longer, or matches any of these, case-insensitive:

- **Always banned:** `stop taking`, `skip` (whole word), `take less`, `lower the dose`, `switch to`, `double` (whole word), `half dose`, `half a dose`, `half tablet`, `half a tablet`, `half pill`, `half a pill`.
- **Banned when the person has a fluid limit:** `drink more`, `extra water`, `stay hydrated`, `plenty of water`, `plenty of fluids`, `more fluids`.

Every screen that shows medicine information also shows the fixed sentence: "Don't stop or change any medicine without talking to her doctor or pharmacist." The interface displays it; the model never writes it.

### 9.5 Model choice and the "remove the AI" test

- **Runtime model (default):** IBM Granite. A Granite Vision model for `recognize`, a Granite instruct model for `explain` and `plan`. The organizers allow any model or API inside the product, so Granite is a choice made for Technical Execution, not a rule. IBM's catalog listed `granite-vision-3-3-2b` and `granite-3-3-8b-instruct` when the brief was written; **confirm the IDs and the team's access before starting** (D1).
- **A small vision model may not read handwritten or partly hidden labels well.** The first Bob milestone that touches a model is therefore an evaluation with a hard gate (E8), before any front-end work.
- **Provider interface:** every AI call goes through one interface with two implementations, `watsonx` and `sample`. Every response carries `"source": "live"` or `"source": "sample"`, and the interface shows it at all times. Sample results are handwritten; they are never called "cached" and never presented as model output.
- **"Remove the AI" test.** If the model calls were removed and the demo looked the same, AI would be an add-on. The bottle photos must really go to the model and the plan must really be generated. Evaluation item E6 measures the AI against a plain dictionary lookup on brand names, misspellings and hidden labels.

## 10. Alert rules and medicine tiers

### 10.1 When to alert (a product decision, not a clinical standard)

| Condition | Alert to caregiver |
|---|---|
| HeatRisk ≥ 3 (red or magenta) | Always |
| HeatRisk = 2 (orange) **and** any of: a tier A medicine, no working AC, lives alone | Yes |
| HeatRisk = 2 and none of the above | Shown in the app only |
| HeatRisk ≤ 1 | None |

Basis: the National Weather Service describes Level 2 as affecting people who are sensitive to heat, and more than half of Maricopa County's 2024 heat deaths happened on "moderate" days.

**Check-ins (§8) run on days at HeatRisk 3 or above.** On a Level 2 alert day the caregiver gets the plan and no automated check-in is sent. In the scenario that means check-ins on Thursday, Friday and Saturday; the demo shows Thursday. This is a product decision to limit how often an older adult and a neighbor are contacted.

### 10.2 Medicine tiers (the team's grouping of CDC's list)

| Tier | Classes in the library | Why this tier | Wording |
|---|---|---|---|
| **A** | Diuretics; ACE inhibitor or ARB **with a diuretic**; antipsychotics; anticholinergic antihistamines; lithium | On CDC's list, with an added reason: CDC's warning about the combination; lithium's narrow range and toxicity in dehydration; published links to heat or dehydration admissions (Kalisch Ellett 2016; Layton 2020) | "CDC lists this medicine type as one that can make heat more dangerous because…" |
| **B** | ACE inhibitor or ARB alone; SSRIs; beta blockers | On CDC's list without an added reason. Evidence on ARBs alone is mixed | "CDC mentions this medicine type. It may…" |
| **Not listed** | For example metformin, atorvastatin | — | "Not listed in the guidance HeatCare uses. That doesn't mean it's safe — ask her pharmacist if unsure." |
