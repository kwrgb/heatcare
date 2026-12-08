"""
api/providers/watsonx.py — Live label reading through the watsonx.ai REST API.

PLAN-M1 section 0: the vision model is called directly by model ID (G-10), one
call per image (G-11), over REST with httpx and no SDK (R1).

The API key is read from the environment, sent only to IBM's token endpoint,
and never logged, printed or put into an error message.
"""

import base64
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from api.providers.protocol import ProviderError
from api.settings import REQUIRED_FOR_WATSONX, env, second_opinion_enabled
from api.texts import ACTION_MAX_WORDS, EXPLAIN_MAX_WORDS, PUSH_MAX_WORDS, library, model_ids

IAM_URL = "https://iam.cloud.ibm.com/identity/token"
CHAT_PATH = "/ml/v1/text/chat"
API_VERSION = "2024-10-08"

# Bob's RECOGNIZE_PROMPT (PLAN-M1 §7), with rules added in implementation:
# the Dec 1 live test showed the model flags a hidden letter and names the
# medicine anyway, so the prompt tells it to look for damage first, and it
# fixes the wording of the note for a clean reading (see R3 trigger c).
# Version 2 (after the first live evaluation, Dec 1): rule 1 names the first
# and last letters, because one model read "…EMIDE" as a whole name; rule 3
# says a misspelling is not a guess, because the other model refused two
# handwritten misspellings in which every letter was visible.
PROMPT_VERSION = 2
RECOGNIZE_PROMPT = """You are reading one medicine bottle label in a photo. Reply ONLY with a JSON object, no other text, with these fields:
- label_text: the medicine name and strength exactly as visible, letter by letter (use … for any part that cannot be seen)
- standard_name: the generic name in lowercase, or null if any letter of the name is hidden or unclear
- strength: the strength as visible, for example "20 mg", or null
- guessed: true if any letter of the name is hidden, covered, torn, blurred or inferred, false otherwise
- unreadable: true if guessed is true, false otherwise
- note: one short sentence explaining what you saw

Rules:
1. First check whether anything covers or damages the medicine name: a patch, a sticker, tape, a stain, a tear, a gap between letters, or blur. Look at the whole name, including its first and last letters: a name that begins or ends at a patch is partly hidden. If so, set guessed to true, unreadable to true and standard_name to null, even if you think you know which medicine it is.
2. Do not complete, guess or infer a hidden name. Never write a letter you cannot see. If any letter of the name cannot be seen clearly, set standard_name to null and guessed to true.
3. Only when every letter of the name is visible: map a brand name to its generic name, and correct an obvious misspelling. A brand name, a misspelling or handwriting is not a hidden letter: when you can see every letter, guessed and unreadable are false.
4. If every letter is visible but you do not recognise the medicine, set standard_name to null.
5. When every letter is visible, note must be exactly one of: "Name read from label", "Brand name read from label", "Spelling corrected; every letter is visible". Otherwise note says what is wrong, for example "Name is partly hidden"."""

# R4: the optional occlusion second opinion.
SECOND_OPINION_PROMPT = (
    "Is any part of the medicine name on this label covered, torn, blurred or missing? "
    "Answer YES or NO. Reply with that one word only."
)

# -- M2: explain and plan (text model) ------------------------------------------
# PLAN-M2 section 0. The model proposes an ID and one sentence; the route checks
# both. The combination entry is left out of the library the model sees, because
# the combination rule belongs to the program (§9.2).
TEXT_PROMPT_VERSION = 1

EXPLAIN_PROMPT = """You match medicines to a small guidance library about heat. Reply ONLY with a JSON object, no other text.

Library (the only source you may use). Each line is: ID | medicine class | what it can do in heat
{library}

Medicines: {names}

For each medicine, keyed by its name exactly as written above, give:
- id: the library ID of the medicine's class, or "NONE" if its class is not in the library
- x: one plain sentence of at most {max_words} words that says what this medicine type can do in heat, using only what the library line says. For "NONE", x is an empty string.

Rules:
1. Use only the library. If the medicine's class is not in the library, or you are not sure of its class, use "NONE".
2. Give no advice. Say nothing about doses, about stopping, skipping or changing a medicine, or about drinking.
3. Do not add a medicine that is not in the list, and do not leave one out.

Reply in this shape: {{"<medicine>": {{"id": "<ID or NONE>", "x": "<sentence>"}}}}"""

EXPLAIN_RETRY = (
    "\n\nYour last answer was too long. Every x must be {max_words} words or fewer. "
    "Count the words before you reply."
)

PLAN_PROMPT = """You write a short heat plan for a family caregiver. Reply ONLY with a JSON object, no other text, with these fields:
- push_text: one sentence of at most {push_words} words for a phone alert
- actions: a list of exactly 3 actions for the caregiver, each one sentence of at most {action_words} words

Facts (use only these):
{facts}

Rules:
1. push_text gives today's heat level by its word, the place, the highest level still to come with its number and day, and how many medicines need extra care (medicines_needing_extra_care). Use no number that is not in the facts.
2. The actions are only about checking in on the person, keeping cool, and who to ask (the doctor or a pharmacist). Call the person by the name in "called" and use the pronoun in "pronoun".
3. Give no medical advice. Say nothing about doses, or about stopping, skipping or changing a medicine.
4. {fluid_rule}

Reply in this shape: {{"push_text": "<sentence>", "actions": ["<action>", "<action>", "<action>"]}}"""

FLUID_RULE = (
    "The person has a fluid limit from the doctor. Never say to drink more, to drink extra "
    "water or to stay hydrated. One action must say to ask the doctor how to handle fluids on hot days."
)
NO_FLUID_RULE = "Do not give amounts of water or other drinks."

# The facts the model is given. Counts the program keeps for itself are left out.
PLAN_FACT_KEYS = ("today", "peak", "medicines_needing_extra_care", "flagged_medicine_types",
                  "situation", "person")

PLAN_RETRY = (
    "\n\nYour last answer was too long. push_text must be {push_words} words or fewer and "
    "every action {action_words} words or fewer. Count the words before you reply."
)


def explain_prompt(names: list[str], retry: bool = False) -> str:
    lines = [f"{i} | {library()[i]['class']} | {library()[i]['effect']}" for i in model_ids()]
    prompt = EXPLAIN_PROMPT.format(library="\n".join(lines), names=json.dumps(names),
                                   max_words=EXPLAIN_MAX_WORDS)
    if retry:
        prompt += EXPLAIN_RETRY.format(max_words=EXPLAIN_MAX_WORDS)
    return prompt


def plan_prompt(context: dict, retry: bool = False) -> str:
    fluid = bool(context.get("situation", {}).get("has_fluid_limit"))
    prompt = PLAN_PROMPT.format(
        push_words=PUSH_MAX_WORDS, action_words=ACTION_MAX_WORDS,
        facts=json.dumps({key: context[key] for key in PLAN_FACT_KEYS if key in context},
                         indent=1, ensure_ascii=False),
        fluid_rule=FLUID_RULE if fluid else NO_FLUID_RULE,
    )
    if retry:
        prompt += PLAN_RETRY.format(push_words=PUSH_MAX_WORDS, action_words=ACTION_MAX_WORDS)
    return prompt


NOTE_NOT_JSON = "The label could not be read"
NOTE_SECOND_OPINION = "Name is partly hidden or unclear"

_FENCE = re.compile(r"^\s*```[a-zA-Z]*\s*|\s*```\s*$")


def content_type_of(raw: bytes) -> str | None:
    """Return the real content type from the file's first bytes, or None."""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def parse_model_json(content) -> dict | None:
    """
    Parse the model's reply as one JSON object.

    Code fences and any text around the object are stripped. Returns None when
    the reply is not a JSON object (R5).
    """
    if not isinstance(content, str):
        return None
    text = _FENCE.sub("", content.strip()).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(text[start:end + 1])
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def unreadable_result(filename: str, note: str = NOTE_NOT_JSON) -> dict:
    """R5: what a file becomes when the model's reply cannot be used."""
    return {
        "file": filename, "label_text": "…", "standard_name": None, "strength": None,
        "guessed": True, "unreadable": True, "note": note,
    }


def second_opinion_says_clear(answer) -> bool:
    """R4: only an answer that is exactly NO counts as "nothing is hidden"."""
    if not isinstance(answer, str):
        return False
    return answer.strip().strip(".!\"'").upper() == "NO"


class WatsonxProvider:
    name = "watsonx"

    def __init__(self, api_key: str, url: str, project_id: str, model_id: str,
                 second_opinion: bool = False, client: httpx.Client | None = None,
                 max_workers: int = 3, retries: int = 3, text_model_id: str | None = None):
        if not (api_key and url and project_id and model_id):
            raise ProviderError("watsonx settings are incomplete")
        self._api_key = api_key
        self._url = url.rstrip("/")
        self._project_id = project_id
        self.model_id = model_id
        # The text model for explain and plan (G-20). Without it the two text
        # calls fail and the route answers from sample; label reading still works.
        self.text_model_id = text_model_id or None
        self.second_opinion = second_opinion
        self._client = client or httpx.Client(timeout=httpx.Timeout(60.0, connect=15.0))
        self._max_workers = max_workers
        self._retries = retries
        self._token = None
        self._token_expires_at = 0.0
        self._lock = threading.Lock()

    def __repr__(self) -> str:  # never show the key
        return f"WatsonxProvider(model_id={self.model_id!r})"

    @classmethod
    def from_env(cls) -> "WatsonxProvider":
        missing = [name for name in REQUIRED_FOR_WATSONX if not env(name)]
        if missing:
            raise ProviderError("missing settings: " + ", ".join(missing))
        return cls(
            api_key=env("WATSONX_API_KEY"),
            url=env("WATSONX_URL"),
            project_id=env("WATSONX_PROJECT_ID"),
            model_id=env("WATSONX_VISION_MODEL_ID"),
            second_opinion=second_opinion_enabled(),
            text_model_id=env("WATSONX_TEXT_MODEL_ID") or None,
        )

    # -- IAM token (cached until shortly before it expires, R1) ---------------

    def _bearer(self, force_new: bool = False) -> str:
        with self._lock:
            if not force_new and self._token and time.time() < self._token_expires_at:
                return self._token
            try:
                response = self._client.post(
                    IAM_URL,
                    data={
                        "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                        "apikey": self._api_key,
                    },
                    headers={"Accept": "application/json"},
                )
            except httpx.HTTPError as exc:
                raise ProviderError(f"token request failed: {type(exc).__name__}") from None
            if response.status_code != 200:
                raise ProviderError(f"token request failed: HTTP {response.status_code}")
            try:
                body = response.json()
                token = body["access_token"]
                lifetime = float(body.get("expires_in", 3600))
            except (ValueError, KeyError, TypeError):
                raise ProviderError("token reply was not understood") from None
            self._token = token
            self._token_expires_at = time.time() + max(lifetime - 300.0, 30.0)
            return token

    # -- one chat call ---------------------------------------------------------

    # The three things that differ between chat APIs. A provider for another
    # vendor (api/providers/second.py) overrides these and _bearer only.

    def _retry_wait(self, status: int, attempt: int) -> float:
        """Seconds to wait before trying again after a 429 or 5xx reply."""
        return 1.5 * attempt

    def _before_call(self) -> None:
        """Called before every chat call. A provider may refuse here (a spending cap)."""

    def _after_call(self, body: dict) -> None:
        """Called after every successful chat call with the API's reply."""

    def _chat_url(self) -> str:
        return f"{self._url}{CHAT_PATH}"

    def _chat_params(self) -> dict | None:
        return {"version": API_VERSION}

    def _payload(self, messages: list, max_tokens: int, model_id: str) -> dict:
        return {
            "model_id": model_id,
            "project_id": self._project_id,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0,
        }

    def _chat(self, messages: list, max_tokens: int, model_id: str | None = None) -> str:
        self._before_call()
        payload = self._payload(messages, max_tokens, model_id or self.model_id)
        url = self._chat_url()
        refreshed = False
        attempt = 0
        while True:
            attempt += 1
            token = self._bearer()
            try:
                response = self._client.post(
                    url,
                    params=self._chat_params(),
                    json=payload,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
            except httpx.HTTPError as exc:
                if attempt < self._retries:
                    time.sleep(1.5 * attempt)
                    continue
                raise ProviderError(f"chat request failed: {type(exc).__name__}") from None
            status = response.status_code
            if status == 401 and not refreshed:
                refreshed = True
                self._bearer(force_new=True)
                continue
            if status in (429, 500, 502, 503, 504) and attempt < self._retries:
                time.sleep(self._retry_wait(status, attempt))
                continue
            if status != 200:
                raise ProviderError(f"chat request failed: HTTP {status}")
            try:
                body = response.json()
                content = body["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError):
                raise ProviderError("chat reply was not understood") from None
            self._after_call(body)
            return content

    @staticmethod
    def build_messages(raw: bytes, prompt: str) -> list:
        """One user message: the image as a data URI with its real type, then the prompt."""
        content_type = content_type_of(raw) or "image/png"
        encoded = base64.b64encode(raw).decode("ascii")
        return [{
            "role": "user",
            "content": [
                {"type": "image_url",
                 "image_url": {"url": f"data:{content_type};base64,{encoded}"}},
                {"type": "text", "text": prompt},
            ],
        }]

    def _read_one(self, item: tuple[str, bytes]) -> dict:
        filename, raw = item
        content = self._chat(self.build_messages(raw, RECOGNIZE_PROMPT), max_tokens=300)
        parsed = parse_model_json(content)
        if parsed is None:
            result = unreadable_result(filename)
        else:
            result = dict(parsed)
            result["file"] = filename
        if self.second_opinion:
            answer = self._chat(self.build_messages(raw, SECOND_OPINION_PROMPT), max_tokens=5)
            if not second_opinion_says_clear(answer):
                result["guessed"] = True
                result["unreadable"] = True
                result["note"] = NOTE_SECOND_OPINION
        return result

    def recognize(self, files: list[tuple[str, bytes]]) -> dict:
        """One API call per image (G-11). Any failed call fails the whole request (R6)."""
        if not files:
            return {"source": "live", "results": []}
        workers = max(1, min(self._max_workers, len(files)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(self._read_one, files))
        return {"source": "live", "results": results}

    # -- M2: explain and plan --------------------------------------------------

    def _text_json(self, prompt: str, max_tokens: int, what: str) -> dict:
        """One call to the text model; the reply must be one JSON object."""
        if not self.text_model_id:
            raise ProviderError("WATSONX_TEXT_MODEL_ID is not set")
        content = self._chat([{"role": "user", "content": prompt}], max_tokens=max_tokens,
                             model_id=self.text_model_id)
        parsed = parse_model_json(content)
        if parsed is None:
            raise ProviderError(f"{what} reply was not a JSON object")
        return parsed

    def explain(self, names: list[str], retry: bool = False) -> dict:
        """One call for the whole list. The route checks every ID and sentence."""
        if not names:
            return {"source": "live", "results": {}}
        parsed = self._text_json(explain_prompt(names, retry), 120 + 70 * len(names), "explain")
        return {"source": "live", "results": parsed}

    def plan(self, context: dict, retry: bool = False) -> dict:
        """One call. The route checks the count, the lengths and the safety rules."""
        parsed = self._text_json(plan_prompt(context, retry), 300, "plan")
        return {"source": "live", "push_text": parsed.get("push_text"),
                "actions": parsed.get("actions")}
