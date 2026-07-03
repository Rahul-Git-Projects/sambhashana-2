"""Local Telugu transcription with faster-whisper (CTranslate2 backend).

Nothing is sent anywhere: the model runs on this machine. Whisper's `small`
model handles Telugu adequately for conversational speech; `medium` is
noticeably better if you have the RAM (set WHISPER_MODEL=medium in .env).
The multilingual models auto-handle the Telugu–English code-switching that
is natural in real conversations.
"""
from __future__ import annotations

import threading
from pathlib import Path

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger("transcriber")


class Transcriber:
    def __init__(self, settings: Settings):
        self.s = settings
        self._model = None
        self._lock = threading.Lock()

    def _ensure_loaded(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from faster_whisper import WhisperModel
                    logger.info("Loading Whisper '%s' (%s/%s)…",
                                self.s.whisper_model, self.s.whisper_device,
                                self.s.whisper_compute_type)
                    self._model = WhisperModel(
                        self.s.whisper_model,
                        device=self.s.whisper_device,
                        compute_type=self.s.whisper_compute_type,
                    )
                    logger.info("Whisper ready")
        return self._model

    def transcribe(self, audio_path: Path) -> tuple[str, float]:
        """Returns (telugu_transcript_with_timestamps, duration_seconds)."""
        model = self._ensure_loaded()
        lines, info = self._run(model, audio_path, vad=True)
        if not lines:
            # Quiet or heavily compressed audio can make the VAD discard
            # everything as "non-speech" — retry once without it.
            logger.warning("VAD removed all audio — retrying without VAD filter")
            lines, info = self._run(model, audio_path, vad=False)
        if not lines:
            raise ValueError(
                "No speech detected in the recording. Play back the .webm in "
                "backend/data/recordings/ — if it is silent, check that the "
                "Meet TAB (with 'Also share tab audio') was selected, the "
                "microphone was not muted, and Chrome has mic permission in "
                "System Settings → Privacy & Security."
            )
        transcript = "\n".join(lines)
        logger.info("Transcribed %.1fs of audio → %d segments",
                    info.duration, len(lines))
        return transcript, float(info.duration)

    def _run(self, model, audio_path: Path, vad: bool):
        segments, info = model.transcribe(
            str(audio_path),
            language=self.s.source_language,
            vad_filter=vad,
            beam_size=5,
        )
        lines = [f"[{_fmt(seg.start)}] {seg.text.strip()}" for seg in segments]
        return lines, info


def _fmt(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    return f"{m:02d}:{s:02d}"
