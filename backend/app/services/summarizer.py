"""English summarisation of Telugu transcripts via the Claude API.

Only the transcript text goes to the API; audio never leaves the machine.
The prompt asks for a warm, family-appropriate summary with a fixed
structure so the PDF renders consistently.
"""
from __future__ import annotations

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger("summarizer")

SYSTEM_PROMPT = (
    "You summarise personal phone/video conversations for a family member's "
    "records. You will receive a timestamped transcript in Telugu (possibly "
    "with natural English code-switching). Write in clear, warm English. "
    "Be faithful to what was actually said; do not invent details. If parts "
    "of the transcript are garbled or unclear, say so rather than guessing."
)


def build_user_prompt(transcript: str, title: str, participants: str) -> str:
    return f"""Summarise this conversation in English.

Call title: {title}
Participants: {participants}

Structure your response EXACTLY as these five markdown sections:

## Overview
2–4 sentences: who spoke about what, and the overall tone of the call.

## Main Topics
Short paragraphs, one per topic discussed, in the order they came up.

## Health & Wellbeing Mentions
Anything said about anyone's health, medicines, doctor visits, sleep, or food.
Write "None mentioned." if there were none.

## Things to Remember / Follow-ups
Commitments, requests, dates, or plans either person mentioned
(e.g. "call back Sunday", "send the photos", "pooja on the 14th").
Write "None." if there were none.

## Notable Moments
1–3 touching, funny, or memorable exchanges, briefly retold in English.

Transcript (Telugu, timestamped):
---
{transcript}
---"""


class Summarizer:
    def __init__(self, settings: Settings):
        self.s = settings
        self._client = None

    @property
    def configured(self) -> bool:
        return bool(self.s.anthropic_api_key)

    def _ensure_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(api_key=self.s.anthropic_api_key)
        return self._client

    def summarize(self, transcript: str, title: str, participants: str) -> str:
        if not transcript.strip():
            raise ValueError("Transcript is empty — nothing to summarise")
        client = self._ensure_client()
        logger.info("Summarising transcript (%d chars) with %s",
                    len(transcript), self.s.claude_model)
        message = client.messages.create(
            model=self.s.claude_model,
            max_tokens=self.s.summary_max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": build_user_prompt(transcript, title, participants),
            }],
        )
        summary = "".join(
            block.text for block in message.content if block.type == "text"
        ).strip()
        logger.info("Summary generated (%d chars)", len(summary))
        return summary
