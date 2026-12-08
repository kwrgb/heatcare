"""
api/routes/health.py — GET /api/health (§14.2).

Reports the provider in use and whether the most recent live call succeeded.
It makes no model call of its own (R11).
"""

from fastapi import APIRouter, Request

from api.providers.watsonx import PROMPT_VERSION

router = APIRouter()


@router.get("/api/health")
def health(request: Request) -> dict:
    provider = request.app.state.provider
    is_sample = provider.name == "sample"
    return {
        "status": "ok",
        "provider": provider.name,
        # null for the sample provider, and null before the first live call.
        "live_call_succeeded": None if is_sample else request.app.state.live_call_succeeded,
        "model_id": provider.model_id,
        # The text model for explain and plan; null when it is not set.
        "text_model_id": getattr(provider, "text_model_id", None),
        "second_opinion": bool(getattr(provider, "second_opinion", False)),
        "prompt_version": None if is_sample else PROMPT_VERSION,
    }
