"""
api/providers/sample.py — Handwritten sample results (§9.5).

These results are written by hand for the six scenario bottles (§11.3). They
are never called "cached" and never presented as model output: the source is
always "sample".
"""

import os

from api.texts import NOT_CHECKED_TEXT, NOT_LISTED_TEXT

# §11.3: the six scenario bottles and their expected readings.
_SCENARIO = {
    "bottle-1.png": {
        "label_text": "LASIX 20 MG", "standard_name": "furosemide", "strength": "20 mg",
        "guessed": False, "unreadable": False, "note": "Brand name read from label",
    },
    "bottle-2.png": {
        "label_text": "LISINOPRIL 10 MG", "standard_name": "lisinopril", "strength": "10 mg",
        "guessed": False, "unreadable": False, "note": "Name read from label",
    },
    "bottle-3.png": {
        "label_text": "Quetiapin 25mg", "standard_name": "quetiapine", "strength": "25 mg",
        "guessed": False, "unreadable": False,
        "note": "Spelling corrected; every letter is visible",
    },
    "bottle-4.png": {
        "label_text": "METFORMIN ER 500 MG", "standard_name": "metformin", "strength": "500 mg",
        "guessed": False, "unreadable": False, "note": "Name read from label",
    },
    "bottle-5.png": {
        "label_text": "ATORVASTATIN 20 MG", "standard_name": "atorvastatin", "strength": "20 mg",
        "guessed": False, "unreadable": False, "note": "Name read from label",
    },
    "bottle-6.png": {
        "label_text": "SER…LINE 50 MG", "standard_name": None, "strength": "50 mg",
        "guessed": True, "unreadable": True, "note": "Name is partly hidden or unclear",
    },
}

# The same six bottles as photos from Dana's camera roll (the stage's photo picker). The sertraline label has
# tape over the middle of the name: HeatCare does not guess it.
_SCENARIO.update({
    "rosa-lasix.jpg": _SCENARIO["bottle-1.png"],
    "rosa-lisinopril.jpg": _SCENARIO["bottle-2.png"],
    "rosa-quetiapine.jpg": _SCENARIO["bottle-3.png"],
    "rosa-metformin.jpg": _SCENARIO["bottle-4.png"],
    "rosa-atorvastatin.jpg": _SCENARIO["bottle-5.png"],
    "rosa-sertraline.jpg": {**_SCENARIO["bottle-6.png"], "note": "Name is partly covered by tape"},
})

# Any other file: the sample provider cannot read a photo, so it abstains.
_UNKNOWN = {
    "label_text": "…", "standard_name": None, "strength": None,
    "guessed": True, "unreadable": True,
    "note": "Sample results cover only the six scenario bottles",
}


# §11.3: handwritten matches for the six scenario medicines. Each sentence
# restates the library entry and nothing else.
_EXPLAIN = {
    "furosemide": {"id": "CDC-DIU", "x": "Can reduce thirst and cause fluid loss and dehydration, with a risk of fainting and falls."},
    "lisinopril": {"id": "CDC-ACE", "x": "Can reduce thirst and lower blood pressure, with a risk of fainting and falls."},
    "quetiapine": {"id": "CDC-APS", "x": "Can reduce sweating and make it harder for the body to control its temperature."},
    "metformin": {"id": "NONE", "x": NOT_LISTED_TEXT},
    "atorvastatin": {"id": "NONE", "x": NOT_LISTED_TEXT},
    "sertraline": {"id": "CDC-SSRI", "x": "Can change how much a person sweats."},
}

# §11.3: the sample plan, word for word. Used only for the scenario itself.
_SCENARIO_PLAN = {
    "push_text": "Extreme heat in Mesa today, the peak of this heat wave. 3 of Mom's medicines need extra care.",
    "actions": [
        "Call Mom this morning and ask how she is feeling.",
        "Ask her to check that the AC is on and cooling.",
        "She has a fluid limit: ask her doctor how to handle fluids on hot days.",
    ],
}

# For any other situation (G-25): a handwritten plan with no name, number,
# place or pronoun in it, so it cannot state something false.
_GENERIC_PUSH = "Dangerous heat is in the forecast. Please check in today."
_GENERIC_ACTIONS = [
    "Call today and ask how things are going.",
    "Ask whether the AC is on and cooling.",
]
_GENERIC_FLUID = "There is a fluid limit: ask the doctor how to handle fluids on hot days."
_GENERIC_NO_FLUID = "Ask a pharmacist any questions about medicines and heat."


def _is_scenario(context: dict) -> bool:
    try:
        return (
            context["person"]["called"] == "Mom"
            and context["person"]["city"] == "Mesa"
            and context["situation"]["has_fluid_limit"] is True
            and context["tier_a_count"] == 3
            and context["today"]["heat_risk"] == 4
            and context["peak"]["heat_risk"] == 4
            and context["peak"]["day"].lower().startswith("thu")
        )
    except (KeyError, TypeError, AttributeError):
        return False


class SampleProvider:
    name = "sample"
    model_id = "sample"
    text_model_id = "sample"
    second_opinion = False

    def explain(self, names: list[str], retry: bool = False) -> dict:
        results = {}
        for name in names:
            entry = _EXPLAIN.get(name)
            if entry is None:
                # No handwritten result: say so. Never "Not listed".
                results[name] = {"id": "NONE", "x": NOT_CHECKED_TEXT, "checked": False}
            else:
                results[name] = dict(entry)
        return {"source": "sample", "results": results}

    def plan(self, context: dict, retry: bool = False) -> dict:
        if _is_scenario(context):
            return {"source": "sample", "push_text": _SCENARIO_PLAN["push_text"],
                    "actions": list(_SCENARIO_PLAN["actions"])}
        fluid = False
        try:
            fluid = context["situation"]["has_fluid_limit"] is True
        except (KeyError, TypeError):
            pass
        last = _GENERIC_FLUID if fluid else _GENERIC_NO_FLUID
        return {"source": "sample", "push_text": _GENERIC_PUSH,
                "actions": [*_GENERIC_ACTIONS, last]}

    def recognize(self, files: list[tuple[str, bytes]]) -> dict:
        results = []
        for filename, _raw in files:
            key = os.path.basename(filename or "").lower()
            result = dict(_SCENARIO.get(key, _UNKNOWN))
            result = {"file": filename, **result}
            results.append(result)
        return {"source": "sample", "results": results}
