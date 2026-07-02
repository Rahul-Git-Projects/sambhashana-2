"""Pipeline: recording → local Whisper transcript → Claude summary → PDF."""
from __future__ import annotations

from pathlib import Path

from app.core.config import Settings
from app.core.logging import get_logger
from app.db.repository import Repository, utcnow
from app.schemas.models import CallRecord, CallStatus
from app.services.pdf_writer import write_summary_pdf
from app.services.summarizer import Summarizer
from app.services.transcriber import Transcriber

logger = get_logger("pipeline")


class CallPipeline:
    def __init__(self, settings: Settings, repo: Repository):
        self.s = settings
        self.repo = repo
        self.transcriber = Transcriber(settings)
        self.summarizer = Summarizer(settings)

    def recording_path(self, call_id: str) -> Path:
        return self.s.recordings_dir / f"{call_id}.webm"

    def pdf_path(self, call_id: str) -> Path:
        return self.s.pdf_dir / f"{call_id}.pdf"

    def transcript_path(self, call_id: str) -> Path:
        return self.s.pdf_dir / f"{call_id}_transcript_te.txt"

    def process(self, call: CallRecord) -> CallRecord:
        """Runs synchronously; intended for a background task/thread."""
        try:
            # 1 — transcribe locally
            call.status = CallStatus.TRANSCRIBING
            call.updated_at = utcnow()
            self.repo.save_call(call)
            transcript, duration = self.transcriber.transcribe(
                self.recording_path(call.id)
            )
            call.transcript = transcript
            call.duration_sec = duration
            self.transcript_path(call.id).write_text(transcript, encoding="utf-8")

            # 2 — summarise with Claude
            call.status = CallStatus.SUMMARIZING
            call.updated_at = utcnow()
            self.repo.save_call(call)
            participants = f"{call.host_email} and {call.invitee_email}"
            call.summary_en = self.summarizer.summarize(
                transcript, call.title, participants
            )

            # 3 — render PDF
            write_summary_pdf(
                self.pdf_path(call.id),
                call.summary_en,
                call.title,
                participants,
                call.created_at,
                call.duration_sec,
            )
            call.pdf_available = True
            call.status = CallStatus.DONE
            logger.info("Call %s fully processed", call.id)
        except Exception as exc:
            logger.exception("Processing failed for call %s", call.id)
            call.status = CallStatus.FAILED
            call.error = str(exc)[:500]
        call.updated_at = utcnow()
        self.repo.save_call(call)
        return call
