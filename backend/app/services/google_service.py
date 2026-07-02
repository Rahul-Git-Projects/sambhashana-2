"""Google integration: OAuth sign-in (Gmail accounts) and Meet link creation.

Meet links are created through the Google Calendar API — inserting an event
with a conferenceData request returns a real meet.google.com link, and this
works with FREE consumer Gmail accounts (no Workspace needed).

Note on recordings: Google's Meet REST API only exposes recordings and
transcripts for paid Workspace editions, which is why Sambhashana records
locally in the browser instead.
"""
from __future__ import annotations

import uuid
from urllib.parse import urlencode

import httpx

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger("google")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
CALENDAR_EVENTS_URL = (
    "https://www.googleapis.com/calendar/v3/calendars/primary/events"
    "?conferenceDataVersion=1&sendUpdates=all"
)

SCOPES = [
    "openid", "email", "profile",
    "https://www.googleapis.com/auth/calendar.events",
]


class GoogleService:
    def __init__(self, settings: Settings):
        self.s = settings

    @property
    def configured(self) -> bool:
        return bool(self.s.google_client_id and self.s.google_client_secret)

    # ------------------------------ OAuth ------------------------------ #
    def auth_url(self, state: str) -> str:
        params = {
            "client_id": self.s.google_client_id,
            "redirect_uri": self.s.oauth_redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",       # refresh token → create Meet links later
            "prompt": "consent",
            "state": state,
        }
        return f"{AUTH_URL}?{urlencode(params)}"

    async def exchange_code(self, code: str) -> dict:
        """code → {access_token, refresh_token, id_token…}"""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(TOKEN_URL, data={
                "code": code,
                "client_id": self.s.google_client_id,
                "client_secret": self.s.google_client_secret,
                "redirect_uri": self.s.oauth_redirect_uri,
                "grant_type": "authorization_code",
            })
        resp.raise_for_status()
        return resp.json()

    async def refresh_access_token(self, refresh_token: str) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(TOKEN_URL, data={
                "refresh_token": refresh_token,
                "client_id": self.s.google_client_id,
                "client_secret": self.s.google_client_secret,
                "grant_type": "refresh_token",
            })
        resp.raise_for_status()
        return resp.json()["access_token"]

    async def userinfo(self, access_token: str) -> dict:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
            )
        resp.raise_for_status()
        return resp.json()  # {email, name, picture, ...}

    # --------------------------- Meet links ---------------------------- #
    async def create_meet_event(
        self, access_token: str, title: str, invitee_email: str,
        start_iso: str, end_iso: str,
    ) -> str:
        """Insert a Calendar event with a Meet conference; returns the Meet link.
        The invitee gets a normal Google Calendar invitation email."""
        body = {
            "summary": title,
            "start": {"dateTime": start_iso},
            "end": {"dateTime": end_iso},
            "attendees": [{"email": invitee_email}],
            "conferenceData": {
                "createRequest": {
                    "requestId": uuid.uuid4().hex,
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            },
        }
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                CALENDAR_EVENTS_URL,
                json=body,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        resp.raise_for_status()
        event = resp.json()
        link = event.get("hangoutLink", "")
        if not link:
            for ep in event.get("conferenceData", {}).get("entryPoints", []):
                if ep.get("entryPointType") == "video":
                    link = ep["uri"]
                    break
        if not link:
            raise RuntimeError("Calendar event created but no Meet link returned")
        logger.info("Meet link created for %s", invitee_email)
        return link
