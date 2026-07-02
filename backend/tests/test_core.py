"""Unit tests — run without Google credentials, Claude key, or Whisper models."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.db.repository import Repository
from app.schemas.models import CallRecord, CallStatus, User
from app.services.summarizer import build_user_prompt
from app.services.pdf_writer import write_summary_pdf, _md_inline


@pytest.fixture
def repo(tmp_path: Path) -> Repository:
    return Repository(tmp_path / "test.db")


def _call(call_id="c1", host="padma@example.com") -> CallRecord:
    now = datetime.now(timezone.utc)
    return CallRecord(
        id=call_id, host_email=host, invitee_email="amma@example.com",
        title="Sunday call with Amma", meet_link="https://meet.google.com/abc",
        status=CallStatus.CREATED, created_at=now, updated_at=now,
    )


class TestAllowlist:
    def test_first_state_empty(self, repo):
        assert repo.allowlist_empty()

    def test_add_and_check_case_insensitive(self, repo):
        repo.allowlist_add("Amma@Gmail.com", "Amma", "owner@x.com")
        assert repo.allowlist_contains("amma@gmail.com")
        assert repo.allowlist_contains("AMMA@GMAIL.COM")

    def test_remove(self, repo):
        repo.allowlist_add("a@b.com", "", "o")
        assert repo.allowlist_remove("a@b.com")
        assert not repo.allowlist_contains("a@b.com")

    def test_list_preserves_label(self, repo):
        repo.allowlist_add("amma@gmail.com", "Amma", "padma@x.com")
        entries = repo.allowlist_all()
        assert entries[0].label == "Amma"


class TestSessions:
    def test_session_roundtrip(self, repo):
        repo.upsert_user(User(email="p@x.com", name="Padma"))
        token = repo.create_session("p@x.com", hours=1)
        assert repo.session_email(token) == "p@x.com"

    def test_expired_session_rejected(self, repo):
        token = repo.create_session("p@x.com", hours=-1)
        assert repo.session_email(token) is None

    def test_deleted_session_rejected(self, repo):
        token = repo.create_session("p@x.com", hours=1)
        repo.delete_session(token)
        assert repo.session_email(token) is None


class TestCalls:
    def test_save_and_get(self, repo):
        repo.save_call(_call())
        loaded = repo.get_call("c1")
        assert loaded.invitee_email == "amma@example.com"
        assert loaded.status == CallStatus.CREATED

    def test_status_progression(self, repo):
        call = _call()
        repo.save_call(call)
        call.status = CallStatus.DONE
        call.summary_en = "## Overview\nA lovely chat."
        repo.save_call(call)
        assert repo.get_call("c1").status == CallStatus.DONE

    def test_list_scoped_to_host(self, repo):
        repo.save_call(_call("c1", host="padma@x.com"))
        repo.save_call(_call("c2", host="someone@else.com"))
        rows = repo.list_calls("padma@x.com")
        assert [r.id for r in rows] == ["c1"]


class TestPrompt:
    def test_prompt_contains_transcript_and_sections(self):
        prompt = build_user_prompt("[00:01] నమస్కారం అమ్మా", "Sunday call", "P and A")
        assert "నమస్కారం అమ్మా" in prompt
        for section in ("Overview", "Main Topics", "Health", "Follow-ups", "Notable"):
            assert section in prompt


class TestPdf:
    def test_md_inline_escapes_and_bolds(self):
        out = _md_inline("**bold** & <tag>")
        assert "<b>bold</b>" in out and "&amp;" in out and "&lt;tag&gt;" in out

    def test_writes_valid_pdf(self, tmp_path):
        out = tmp_path / "s.pdf"
        write_summary_pdf(
            out,
            "## Overview\nAmma is doing well.\n\n## Main Topics\n- Health\n- Festival plans",
            "Sunday call with Amma",
            "Padma and Amma",
            datetime.now(timezone.utc),
            754.0,
        )
        data = out.read_bytes()
        assert data[:5] == b"%PDF-" and len(data) > 1000
