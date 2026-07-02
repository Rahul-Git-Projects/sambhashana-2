"""SQLite persistence: allowlist, sessions, call records."""
from __future__ import annotations

import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.schemas.models import (
    AllowlistEntry, CallRecord, CallStatus, CallSummaryRow, User,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS allowlist (
    email TEXT PRIMARY KEY,
    label TEXT NOT NULL DEFAULT '',
    added_by TEXT NOT NULL DEFAULT '',
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    email TEXT PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    picture TEXT NOT NULL DEFAULT '',
    is_owner INTEGER NOT NULL DEFAULT 0,
    refresh_token TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    email TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calls (
    id TEXT PRIMARY KEY,
    host_email TEXT NOT NULL,
    invitee_email TEXT NOT NULL,
    title TEXT NOT NULL,
    meet_link TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'te',
    duration_sec REAL,
    transcript TEXT NOT NULL DEFAULT '',
    summary_en TEXT NOT NULL DEFAULT '',
    pdf_available INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_calls_host ON calls (host_email, created_at DESC);
"""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Repository:
    def __init__(self, db_path: Path):
        self._db_path = db_path
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ------------------------------ allowlist ----------------------------- #
    def allowlist_empty(self) -> bool:
        with self._connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM allowlist").fetchone()[0] == 0

    def allowlist_contains(self, email: str) -> bool:
        with self._connect() as conn:
            return conn.execute(
                "SELECT 1 FROM allowlist WHERE email = ?", (email.lower(),)
            ).fetchone() is not None

    def allowlist_add(self, email: str, label: str, added_by: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO allowlist (email, label, added_by, added_at) "
                "VALUES (?, ?, ?, ?)",
                (email.lower(), label, added_by, utcnow().isoformat()),
            )

    def allowlist_remove(self, email: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute(
                "DELETE FROM allowlist WHERE email = ?", (email.lower(),)
            ).rowcount > 0

    def allowlist_all(self) -> list[AllowlistEntry]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM allowlist ORDER BY added_at").fetchall()
        return [
            AllowlistEntry(
                email=r["email"], label=r["label"], added_by=r["added_by"],
                added_at=datetime.fromisoformat(r["added_at"]),
            ) for r in rows
        ]

    # -------------------------------- users ------------------------------- #
    def upsert_user(self, user: User, refresh_token: str = "") -> None:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT refresh_token FROM users WHERE email = ?", (user.email,)
            ).fetchone()
            token = refresh_token or (existing["refresh_token"] if existing else "")
            conn.execute(
                "INSERT OR REPLACE INTO users (email, name, picture, is_owner, refresh_token) "
                "VALUES (?, ?, ?, ?, ?)",
                (user.email, user.name, user.picture, int(user.is_owner), token),
            )

    def get_user(self, email: str) -> User | None:
        with self._connect() as conn:
            r = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not r:
            return None
        return User(email=r["email"], name=r["name"], picture=r["picture"],
                    is_owner=bool(r["is_owner"]))

    def get_refresh_token(self, email: str) -> str:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT refresh_token FROM users WHERE email = ?", (email,)
            ).fetchone()
        return r["refresh_token"] if r else ""

    # ------------------------------ sessions ------------------------------ #
    def create_session(self, email: str, hours: int) -> str:
        token = secrets.token_urlsafe(32)
        expires = (utcnow() + timedelta(hours=hours)).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (token, email, expires_at) VALUES (?, ?, ?)",
                (token, email, expires),
            )
        return token

    def session_email(self, token: str) -> str | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT email, expires_at FROM sessions WHERE token = ?", (token,)
            ).fetchone()
        if not r or datetime.fromisoformat(r["expires_at"]) < utcnow():
            return None
        return r["email"]

    def delete_session(self, token: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))

    # -------------------------------- calls ------------------------------- #
    def save_call(self, call: CallRecord) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO calls
                   (id, host_email, invitee_email, title, meet_link, status, language,
                    duration_sec, transcript, summary_en, pdf_available, error,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (call.id, call.host_email, call.invitee_email, call.title,
                 call.meet_link, call.status.value, call.language, call.duration_sec,
                 call.transcript, call.summary_en, int(call.pdf_available), call.error,
                 call.created_at.isoformat(), call.updated_at.isoformat()),
            )

    def get_call(self, call_id: str) -> CallRecord | None:
        with self._connect() as conn:
            r = conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
        return _row_to_call(r) if r else None

    def list_calls(self, host_email: str, limit: int = 50) -> list[CallSummaryRow]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, invitee_email, title, status, duration_sec, pdf_available, "
                "created_at FROM calls WHERE host_email = ? "
                "ORDER BY created_at DESC LIMIT ?",
                (host_email, limit),
            ).fetchall()
        return [
            CallSummaryRow(
                id=r["id"], invitee_email=r["invitee_email"], title=r["title"],
                status=r["status"], duration_sec=r["duration_sec"],
                pdf_available=bool(r["pdf_available"]),
                created_at=datetime.fromisoformat(r["created_at"]),
            ) for r in rows
        ]


def _row_to_call(r: sqlite3.Row) -> CallRecord:
    return CallRecord(
        id=r["id"], host_email=r["host_email"], invitee_email=r["invitee_email"],
        title=r["title"], meet_link=r["meet_link"], status=CallStatus(r["status"]),
        language=r["language"], duration_sec=r["duration_sec"],
        transcript=r["transcript"], summary_en=r["summary_en"],
        pdf_available=bool(r["pdf_available"]), error=r["error"],
        created_at=datetime.fromisoformat(r["created_at"]),
        updated_at=datetime.fromisoformat(r["updated_at"]),
    )
