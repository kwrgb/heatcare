"""
api/main.py — The HeatCare FastAPI app.

Start locally with:  uvicorn api.main:app --reload
With no credentials the app runs on the sample provider.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.providers import get_provider
from api.routes import demo, escalation, explain, health, plan, recognize, scenario
from api.settings import ROOT, load_env_file

load_env_file()


def create_app(provider=None) -> FastAPI:
    """Build the app. The provider is chosen once, at startup (§9.5)."""
    app = FastAPI(title="HeatCare API", version="0.1.0")
    app.state.provider = provider if provider is not None else get_provider()
    app.state.live_call_succeeded = None   # outcome of the most recent live call (R11)
    app.include_router(health.router)
    app.include_router(recognize.router)
    app.include_router(explain.router)
    app.include_router(plan.router)
    app.include_router(escalation.router)
    app.include_router(scenario.router)
    app.include_router(demo.router)
    @app.middleware("http")
    async def no_store(request, call_next):
        """A local demo: never let a browser keep an old page, script or style (a stale app.css broke a run)."""
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    web = ROOT / "web"
    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


app = create_app()
