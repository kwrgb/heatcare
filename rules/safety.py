"""
rules/safety.py — Safety check on AI-generated text.

§9.4: A generated string is rejected if it is empty, is 220 characters or longer,
or matches any of the banned phrases (case-insensitive).
Whole-word matching is used for `skip` and `double`.
"""

import re

# Always-banned phrases (case-insensitive).
# `skip` and `double` require whole-word matching.
_ALWAYS_BANNED = [
    "stop taking",
    r"\bskip\b",
    "take less",
    "lower the dose",
    "switch to",
    r"\bdouble\b",
    "half dose",
    "half a dose",
    "half tablet",
    "half a tablet",
    "half pill",
    "half a pill",
]

# Banned only when the person has a fluid limit.
_FLUID_BANNED = [
    "drink more",
    "extra water",
    "stay hydrated",
    "plenty of water",
    "plenty of fluids",
    "more fluids",
]


def is_safe(text: str, has_fluid_limit: bool = False) -> bool:
    """
    Return True if the generated text passes all safety checks, False otherwise.

    Rejects:
    - Empty string
    - String of 220 characters or longer
    - Any always-banned phrase (case-insensitive; whole-word for 'skip' and 'double')
    - Any fluid-limit phrase when has_fluid_limit is True
    """
    if not text:
        return False
    if len(text) >= 220:
        return False

    lower = text.lower()

    for pattern in _ALWAYS_BANNED:
        if re.search(pattern, lower):
            return False

    if has_fluid_limit:
        for phrase in _FLUID_BANNED:
            if phrase in lower:
                return False

    return True
