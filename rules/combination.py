"""
rules/combination.py — Combination rule (§9.2).

Program (never the model): if a diuretic is present, any ACE inhibitor or ARB
is raised to tier A and tagged CDC-COMBO.
"""

import copy


def apply_combination_rule(medicines: list) -> list:
    """
    Apply the combination rule to a list of medicine dicts.

    Each medicine dict must have at least:
        {"standard_name": str, "library_id": str, "tier": str}

    If any medicine has library_id == "CDC-DIU", every medicine with
    library_id in {"CDC-ACE", "CDC-ARB"} has its tier set to "A" and
    gains a "tag" of "CDC-COMBO".

    Returns a new list (does not mutate input).
    """
    result = copy.deepcopy(medicines)
    has_diuretic = any(m.get("library_id") == "CDC-DIU" for m in result)
    if has_diuretic:
        for m in result:
            if m.get("library_id") in {"CDC-ACE", "CDC-ARB"}:
                m["tier"] = "A"
                m["tag"] = "CDC-COMBO"
    return result
