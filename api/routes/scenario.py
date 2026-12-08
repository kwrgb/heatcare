"""
api/routes/scenario.py — GET /api/scenario and POST /api/pharmacy/roster (§11, §14.1).

The scenario is fixed, synthetic data. The roster is computed from the two
episodes the browser holds, so the pharmacy view and the caregiver app always
read the same state.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from scenario import data

router = APIRouter()


class RosterBody(BaseModel):
    rosa: dict
    walter: dict


@router.get("/api/scenario")
def get_scenario() -> dict:
    return data.scenario()


@router.post("/api/pharmacy/roster")
def pharmacy_roster(body: RosterBody) -> dict:
    for episode in (body.rosa, body.walter):
        if not isinstance(episode.get("timeline"), list) or "state" not in episode:
            raise HTTPException(status_code=422, detail="The episode is not in the engine's shape")
    return data.roster(body.rosa, body.walter)
