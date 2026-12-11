"""
api/routes/demo.py — The interactive demo's shared session (PLAN-Interactive, slice B).

GET  /api/demo/photo/{i}  a photo Dana added, for the screens to show
GET  /api/demo/state      everything the screens show; `?since=<version>` answers
                          {"version": n, "changed": false} when nothing is new
POST /api/demo/act        one thing a person does: {"actor", "action", "payload"}
POST /api/demo/photos     bottle photos Dana adds (multipart, as /api/recognize)
POST /api/demo/clock      move the simulated clock: {"minutes"} or {"to": "Thu 12:00"} or {"next_day": true}
POST /api/demo/reset      start again

The session decides nothing about escalation: see api/demo_session.py.
"""

import os
import re
import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel

from api.demo_session import IDLE_SECONDS, DemoSession, get_session, per_visitor
from api.routes.recognize import MAX_BYTES, MAX_FILES, content_type_of

router = APIRouter()

COOKIE = "heatcare_demo"
_VISITOR = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def session_of(request: Request, response: Response) -> DemoSession:
    """The session these screens share. On a public link (HEATCARE_SESSIONS=visitor) it is the visitor's own:
    a random id in a cookie, with nothing about the person in it."""
    if not per_visitor():
        return get_session(request.app)
    visitor = request.cookies.get(COOKIE, "")
    if not _VISITOR.match(visitor):
        visitor = secrets.token_urlsafe(18)
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").startswith("https")
    response.set_cookie(COOKIE, visitor, max_age=IDLE_SECONDS, httponly=True, samesite="lax", secure=https, path="/")
    return get_session(request.app, visitor)


class ActBody(BaseModel):
    actor: str
    action: str
    payload: dict = {}


class ClockBody(BaseModel):
    minutes: int | None = None
    to: str | None = None
    next_day: bool = False


@router.get("/api/demo/state")
def demo_state(since: int | None = None, session: DemoSession = Depends(session_of)) -> dict:
    if since is not None and since == session.version:
        return {"version": session.version, "changed": False}
    # "visitor": a public link, one story per visitor. The stage starts every opening at the title card then (it
    # resets this visitor's story on load): a link somebody opens again must not resume in the middle of a story.
    return {**session.state(), "visitor": per_visitor()}


@router.post("/api/demo/act")
def demo_act(body: ActBody, session: DemoSession = Depends(session_of)) -> dict:
    return session.act(body.actor, body.action, body.payload)


@router.post("/api/demo/photos")
def demo_photos(files: list[UploadFile] = File(...), session: DemoSession = Depends(session_of)) -> dict:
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
    return session.add_medicines(items)


@router.get("/api/demo/photo/{index}")
def demo_photo(index: int, session: DemoSession = Depends(session_of)) -> Response:
    """A photo Dana added, so every screen can show it. Held in memory with the session."""
    raw = session.photo(index)
    return Response(content=raw, media_type=content_type_of(raw) or "application/octet-stream")


@router.post("/api/demo/clock")
def demo_clock(body: ClockBody, session: DemoSession = Depends(session_of)) -> dict:
    return session.move_clock(minutes=body.minutes, to=body.to, next_day=body.next_day)


@router.post("/api/demo/undo")
def demo_undo(session: DemoSession = Depends(session_of)) -> dict:
    """A presenter's tool: put the story back as it was before the last step."""
    return session.undo()


@router.post("/api/demo/reset")
def demo_reset(session: DemoSession = Depends(session_of)) -> dict:
    return session.reset()
