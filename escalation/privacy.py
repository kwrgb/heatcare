"""
escalation/privacy.py — Privacy check for messages sent to a local contact (§8.6).

Every rendered message to a local contact is tested with the person's and the
contact's first names masked. The message is rejected (returns False) if it
contains any of the following, case-insensitive:

  - words starting with: medic, pill, drug, prescri, pharmac, doctor, diagnos,
                          health, hospital, clinic, illness
  - the whole words: med, meds, dose, doses, dosage, condition, conditions, sick
  - any medicine name or brand name on file for that person
  - any class name in the guidance library (loaded from library/guidance.json)

Returns True if the message passes all checks.
"""

import json
import os
import re
from typing import List


# ---------------------------------------------------------------------------
# Word-start prefixes (§8.6)
# ---------------------------------------------------------------------------

_BANNED_STARTS = [
    "medic", "pill", "drug", "prescri", "pharmac",
    "doctor", "diagnos", "health", "hospital", "clinic", "illness",
]

# ---------------------------------------------------------------------------
# Banned whole words (§8.6)
# ---------------------------------------------------------------------------

_BANNED_WHOLE_WORDS = [
    "med", "meds", "dose", "doses", "dosage",
    "condition", "conditions", "sick",
]

# ---------------------------------------------------------------------------
# Guidance library class terms (loaded once at import time)
# ---------------------------------------------------------------------------

def _load_class_terms() -> List[str]:
    """
    Load class names from guidance.json and split multi-word classes into
    individual terms to ban.

    Decision G-06: ban exact class strings from guidance.json, matched as
    whole words, case-insensitively.
    """
    here = os.path.dirname(__file__)
    guidance_path = os.path.join(here, "..", "library", "guidance.json")
    with open(guidance_path) as f:
        entries = json.load(f)
    terms = set()
    for entry in entries:
        cls = entry["class"]
        # Add the whole class string as a term
        terms.add(cls.lower())
        # Also add individual words for multi-word classes, so e.g. "diuretic"
        # is caught even if the caller only passes that word.
        for word in cls.lower().split():
            terms.add(word)
    # Remove very common words that are not medical terms
    # (e.g. "or", "with", "a" from "ACE inhibitor or ARB with a diuretic")
    _stopwords = {"or", "with", "a", "an", "the", "and"}
    terms -= _stopwords
    return sorted(terms)


_GUIDANCE_CLASS_TERMS = _load_class_terms()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def privacy_check(
    text: str,
    person_first: str,
    contact_first: str,
    medicines_on_file: List[str],
    class_names: List[str] = None,
) -> bool:
    """
    Return True if the rendered message passes the privacy check, False if rejected.

    Parameters
    ----------
    text            : The rendered message text to check.
    person_first    : First name of the older adult (masked before testing).
    contact_first   : First name of the local contact (masked before testing).
    medicines_on_file: List of medicine/brand names on file for this person.
    class_names     : Optional override list of guidance class terms. If None,
                      the terms loaded from guidance.json are used.
    """
    if class_names is None:
        class_names = _GUIDANCE_CLASS_TERMS

    # Mask both first names (case-insensitive) before testing
    masked = text
    if person_first:
        masked = re.sub(re.escape(person_first), "PERSON", masked, flags=re.IGNORECASE)
    if contact_first:
        masked = re.sub(re.escape(contact_first), "CONTACT", masked, flags=re.IGNORECASE)

    lower = masked.lower()

    # 1. Words starting with banned prefixes
    for prefix in _BANNED_STARTS:
        pattern = r"\b" + re.escape(prefix)
        if re.search(pattern, lower):
            return False

    # 2. Banned whole words
    for word in _BANNED_WHOLE_WORDS:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, lower):
            return False

    # 3. Medicine / brand names on file
    for med_name in medicines_on_file:
        if not med_name:
            continue
        pattern = r"\b" + re.escape(med_name.lower()) + r"\b"
        if re.search(pattern, lower):
            return False

    # 4. Guidance library class terms (whole-word match per G-06)
    for term in class_names:
        if not term:
            continue
        pattern = r"\b" + re.escape(term.lower()) + r"\b"
        if re.search(pattern, lower):
            return False

    return True
