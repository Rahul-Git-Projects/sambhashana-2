"""API contracts."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class CallStatus(str, Enum):
    CREATED = "created"          # Meet link generated
    RECORDED = "recorded"        # audio uploaded
    TRANSCRIBING = "transcribing"
    SUMMARIZING = "summarizing"
    DONE = "done"
    FAILED = "failed"


class User(BaseModel):
    email: EmailStr
    name: str = ""
    picture: str = ""
    is_owner: bool = False


class AllowlistEntry(BaseModel):
    email: EmailStr
    label: str = ""              # e.g. "Amma"
    added_by: str = ""
    added_at: Optional[datetime] = None


class AllowlistAdd(BaseModel):
    email: EmailStr
    label: str = Field(default="", max_length=60)


class MeetingCreate(BaseModel):
    invitee_email: EmailStr
    title: str = Field(default="Sambhashana call", max_length=120)


class CallRecord(BaseModel):
    id: str
    host_email: str
    invitee_email: str
    title: str
    meet_link: str = ""
    status: CallStatus
    language: str = "te"
    duration_sec: Optional[float] = None
    transcript: str = ""          # Telugu (source language)
    summary_en: str = ""          # English summary (markdown-ish)
    pdf_available: bool = False
    error: str = ""
    created_at: datetime
    updated_at: datetime


class CallSummaryRow(BaseModel):
    id: str
    invitee_email: str
    title: str
    status: CallStatus
    duration_sec: Optional[float] = None
    pdf_available: bool = False
    created_at: datetime
