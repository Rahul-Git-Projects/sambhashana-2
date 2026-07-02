"""API routes for Sambhashana."""
from __future__ import annotations

import secrets
import uuid
from datetime import timedelta

from fastapi import (
    APIRouter, BackgroundTasks, Cookie, Depends, File, HTTPException,
    Request, Response, UploadFile,
)
from fastapi.responses import FileResponse, RedirectResponse

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.db.repository import Repository, utcnow
from app.schemas.models import (
    AllowlistAdd, AllowlistEntry, CallRecord, CallStatus, CallSummaryRow,
    MeetingCreate, User,
)

logger = get_logger("api")
router = APIRouter()

_pending_oauth_states: set[str] = set()

SESSION_COOKIE = "sambhashana_session"


# ------------------------------ dependencies ------------------------------ #
def repo(request: Request) -> Repository:
    return request.app.state.repo


def google(request: Request):
    return request.app.state.google


def pipeline(request: Request):
    return request.app.state.pipeline


def current_user(
    request: Request,
    session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> User:
    r: Repository = request.app.state.repo
    email = r.session_email(session) if session else None
    if not email:
        raise HTTPException(status_code=401, detail="Not signed in")
    user = r.get_user(email)
    if not user:
        raise HTTPException(status_code=401, detail="Unknown user")
    return user


def owner_only(user: User = Depends(current_user)) -> User:
    if not user.is_owner:
        raise HTTPException(status_code=403, detail="Owner access required")
    return user


# ---------------------------------- auth ---------------------------------- #
@router.get("/auth/login")
def login(request: Request):
    g = google(request)
    if not g.configured:
        raise HTTPException(
            status_code=503,
            detail="Google OAuth not configured — set GOOGLE_CLIENT_ID and "
                   "GOOGLE_CLIENT_SECRET in backend/.env (see README).",
        )
    state = secrets.token_urlsafe(16)
    _pending_oauth_states.add(state)
    return RedirectResponse(g.auth_url(state))


@router.get("/auth/callback")
async def callback(
    request: Request, code: str = "", state: str = "", error: str = "",
    settings: Settings = Depends(get_settings),
):
    if error or not code:
        raise HTTPException(status_code=400, detail=f"Google sign-in failed: {error}")
    if state not in _pending_oauth_states:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    _pending_oauth_states.discard(state)

    g, r = google(request), repo(request)
    tokens = await g.exchange_code(code)
    info = await g.userinfo(tokens["access_token"])
    email = info["email"].lower()

    # First ever sign-in becomes the owner and is auto-allowlisted.
    first_user = r.allowlist_empty()
    if first_user:
        r.allowlist_add(email, label="Owner", added_by=email)
    elif not r.allowlist_contains(email):
        raise HTTPException(
            status_code=403,
            detail=f"{email} is not on the allowlist. Ask the owner to add it.",
        )

    user = User(
        email=email,
        name=info.get("name", ""),
        picture=info.get("picture", ""),
        is_owner=first_user or (r.get_user(email).is_owner if r.get_user(email) else False),
    )
    r.upsert_user(user, refresh_token=tokens.get("refresh_token", ""))
    token = r.create_session(email, settings.session_hours)

    resp = RedirectResponse(settings.frontend_origin)
    resp.set_cookie(
        SESSION_COOKIE, token, httponly=True, samesite="lax",
        max_age=int(timedelta(hours=settings.session_hours).total_seconds()),
    )
    return resp


@router.post("/auth/logout")
def logout(
    request: Request, response: Response,
    session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
):
    if session:
        repo(request).delete_session(session)
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@router.get("/auth/me", response_model=User)
def me(user: User = Depends(current_user)) -> User:
    return user


# -------------------------------- allowlist -------------------------------- #
@router.get("/allowlist", response_model=list[AllowlistEntry])
def allowlist(request: Request, user: User = Depends(current_user)):
    return repo(request).allowlist_all()


@router.post("/allowlist", response_model=list[AllowlistEntry])
def allowlist_add(
    body: AllowlistAdd, request: Request, user: User = Depends(owner_only),
):
    r = repo(request)
    r.allowlist_add(body.email, body.label, added_by=user.email)
    logger.info("%s allowlisted %s (%s)", user.email, body.email, body.label)
    return r.allowlist_all()


@router.delete("/allowlist/{email}")
def allowlist_remove(
    email: str, request: Request, user: User = Depends(owner_only),
):
    if email.lower() == user.email:
        raise HTTPException(status_code=400, detail="Owner cannot remove themselves")
    if not repo(request).allowlist_remove(email):
        raise HTTPException(status_code=404, detail="Not on the allowlist")
    return {"removed": email}


# --------------------------------- meetings -------------------------------- #
@router.post("/calls", response_model=CallRecord)
async def create_call(
    body: MeetingCreate, request: Request,
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
):
    g, r = google(request), repo(request)
    refresh = r.get_refresh_token(user.email)
    if not refresh:
        raise HTTPException(
            status_code=400,
            detail="No Google refresh token stored — sign out and sign in again.",
        )
    access = await g.refresh_access_token(refresh)
    now = utcnow()
    meet_link = await g.create_meet_event(
        access, body.title, body.invitee_email,
        start_iso=now.isoformat(),
        end_iso=(now + timedelta(hours=1)).isoformat(),
    )
    call = CallRecord(
        id=uuid.uuid4().hex[:12],
        host_email=user.email,
        invitee_email=body.invitee_email,
        title=body.title,
        meet_link=meet_link,
        status=CallStatus.CREATED,
        created_at=now, updated_at=now,
    )
    r.save_call(call)
    return call


@router.get("/calls", response_model=list[CallSummaryRow])
def list_calls(request: Request, user: User = Depends(current_user)):
    return repo(request).list_calls(user.email)


@router.get("/calls/{call_id}", response_model=CallRecord)
def get_call(call_id: str, request: Request, user: User = Depends(current_user)):
    call = repo(request).get_call(call_id)
    if not call or call.host_email != user.email:
        raise HTTPException(status_code=404, detail="Call not found")
    return call


# --------------------------- recording + pipeline --------------------------- #
@router.post("/calls/{call_id}/recording", response_model=CallRecord)
async def upload_recording(
    call_id: str,
    request: Request,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
):
    r, p = repo(request), pipeline(request)
    call = r.get_call(call_id)
    if not call or call.host_email != user.email:
        raise HTTPException(status_code=404, detail="Call not found")

    dest = p.recording_path(call_id)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    size = 0
    with open(dest, "wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > max_bytes:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="Recording too large")
            out.write(chunk)

    call.status = CallStatus.RECORDED
    call.updated_at = utcnow()
    r.save_call(call)
    # Heavy work (Whisper + Claude + PDF) runs after the response returns.
    background.add_task(p.process, call)
    return call


@router.get("/calls/{call_id}/pdf")
def download_pdf(call_id: str, request: Request, user: User = Depends(current_user)):
    call = repo(request).get_call(call_id)
    if not call or call.host_email != user.email:
        raise HTTPException(status_code=404, detail="Call not found")
    path = pipeline(request).pdf_path(call_id)
    if not call.pdf_available or not path.exists():
        raise HTTPException(status_code=404, detail="PDF not ready")
    safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in call.title)
    return FileResponse(path, media_type="application/pdf",
                        filename=f"{safe_title or 'summary'}.pdf")


@router.get("/health")
def health(request: Request, settings: Settings = Depends(get_settings)):
    return {
        "status": "ok",
        "google_configured": google(request).configured,
        "claude_configured": bool(settings.anthropic_api_key),
        "whisper_model": settings.whisper_model,
    }
