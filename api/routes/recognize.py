"""
api/routes/recognize.py — POST /api/recognize (§9.1) and its program check.

The model proposes; the program checks. The check runs here, after the provider
returns and before the response is built, so it runs for every provider.
"""

import logging
import os
import re

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from api.providers import ProviderError, SampleProvider
from api.providers.watsonx import content_type_of
from rules.safety import is_safe

router = APIRouter()
log = logging.getLogger("heatcare.recognize")

# G-14 (decided): 1 to 6 files, 5 MB each, PNG or JPEG.
MAX_FILES = 6
MAX_BYTES = 5 * 1024 * 1024

# R3 (b): a masking mark or word in label_text.
MASK_MARKS = ("…", "...", "*", "?", "_", "█", "▇", "[")
MASK_WORDS = ("hidden", "obscured", "unclear", "illegible")

# R3 (c): a word of doubt in the note.
DOUBT_WORDS = (
    "hidden", "obscured", "covered", "torn", "blur", "cannot", "can't", "can’t",
    "unclear", "appears to be", "likely", "probably", "guess",
)

# Fixed notes. The model's own note is never shown for a refused name, because
# it may contain the name the model guessed.
NOTE_REFUSED = "Name is partly hidden or unclear"
NOTE_NOT_RECOGNISED = "Medicine name was not recognised"
NOTE_DEFAULT = "Name read from label"

_NAME_OK = re.compile(r"^[a-z][a-z \-]{1,59}$")


def _text(value, limit: int = 120) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


def _name(value) -> str | None:
    """A usable generic name in lowercase, or None."""
    name = _text(value, 80).lower()
    if name in ("", "null", "none", "unknown", "n/a"):
        return None
    return name if _NAME_OK.match(name) else None


def _letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def has_mask(label_text: str) -> bool:
    lower = label_text.lower()
    return any(mark in label_text for mark in MASK_MARKS) or any(w in lower for w in MASK_WORDS)


def has_doubt(note: str) -> bool:
    lower = note.lower()
    return any(word in lower for word in DOUBT_WORDS)


def refusal_reasons(raw: dict) -> list[str]:
    """Every reason the program refuses the model's name. Empty means accepted."""
    reasons = []
    # (a) Bob's check: the model's own flags, or no name.
    if raw.get("guessed") is not False:
        reasons.append("guessed")
    if raw.get("unreadable") is not False:
        reasons.append("unreadable")
    if _name(raw.get("standard_name")) is None:
        reasons.append("no_name")
    # (b) and (c): do not trust the model's own flags.
    label_text = _text(raw.get("label_text"))
    if has_mask(label_text):
        reasons.append("label_mark")
    if has_doubt(_text(raw.get("note"), 400)):
        reasons.append("note_doubt")
    # §9.4 applies to all generated text.
    if label_text and not is_safe(label_text):
        reasons.append("label_unsafe")
    return reasons


def program_check(raw: dict, filename: str | None = None) -> dict:
    """
    Return the §9.1 object for one file, with the program check applied.

    If any refusal reason holds, standard_name is forced to null and guessed
    and unreadable are set to true (R3). The caregiver then chooses the name.
    """
    raw = raw if isinstance(raw, dict) else {}
    file = filename if filename is not None else _text(raw.get("file"))
    label_text = _text(raw.get("label_text"))
    proposed = _name(raw.get("standard_name"))
    strength = _text(raw.get("strength"), 40) or None
    if strength and not is_safe(strength):
        strength = None
    note = _text(raw.get("note"), 400)
    reasons = refusal_reasons(raw)

    if not reasons:
        return {
            "file": file, "label_text": label_text, "standard_name": proposed,
            "strength": strength, "guessed": False, "unreadable": False,
            "note": note if is_safe(note) else NOTE_DEFAULT,   # R13
        }

    if reasons == ["no_name"]:
        # Every letter was reported visible, but there is no name to offer.
        return {
            "file": file, "label_text": label_text, "standard_name": None,
            "strength": strength, "guessed": True, "unreadable": True,
            "note": NOTE_NOT_RECOGNISED,
        }

    # Refused. A hidden name must not reach the caregiver through label_text
    # either: keep the model's text only when it marks the gap and does not
    # contain the name the model proposed.
    keeps_gap = has_mask(label_text) and "label_unsafe" not in reasons
    leaks_name = bool(proposed) and _letters(proposed) in _letters(label_text)
    if not keeps_gap or leaks_name:
        label_text = "… " + strength if strength else "…"
    return {
        "file": file, "label_text": label_text, "standard_name": None,
        "strength": strength, "guessed": True, "unreadable": True,
        "note": NOTE_REFUSED,
    }


def run_recognize(app, items: list[tuple[str, bytes]]) -> dict:
    """Call the active provider, fall back to sample on failure, apply the check."""
    provider = app.state.provider
    is_sample = provider.name == "sample"
    try:
        out = provider.recognize(items)
        results = out["results"]
        source = out["source"]
        if (source not in ("live", "sample") or not isinstance(results, list)
                or len(results) != len(items)):
            raise ProviderError("provider reply did not match the request")
        if not is_sample:
            app.state.live_call_succeeded = True
    except Exception as exc:
        if is_sample:
            raise
        # R6: no mixing. One failed file sends the whole request to sample.
        app.state.live_call_succeeded = False
        reason = str(exc) if isinstance(exc, ProviderError) else type(exc).__name__
        log.warning("Live call failed (%s); the whole request is answered from sample", reason)
        out = SampleProvider().recognize(items)
        results, source = out["results"], "sample"
    if is_sample:
        source = "sample"   # a sample result is never labeled live
    checked = [program_check(result, filename=name) for result, (name, _raw) in zip(results, items)]
    return {"source": source, "results": checked}


@router.post("/api/recognize")
def recognize(request: Request, files: list[UploadFile] = File(...)) -> dict:
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(status_code=400, detail=f"Send 1 to {MAX_FILES} files")
    items = []
    for upload in files:
        raw = upload.file.read(MAX_BYTES + 1)
        name = os.path.basename(upload.filename or "") or "file"
        if len(raw) > MAX_BYTES:
            raise HTTPException(status_code=413, detail=f"{name} is larger than 5 MB")
        if content_type_of(raw) is None:
            raise HTTPException(status_code=415, detail=f"{name} is not a PNG or JPEG image")
        items.append((name, raw))
    return run_recognize(request.app, items)
