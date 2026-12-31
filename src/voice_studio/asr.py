"""Listen back to generated speech with Whisper."""

from __future__ import annotations

import gc
import logging
import os
from pathlib import Path

from . import models
from .config import StudioError


class Listener:
    def __init__(self, model_key: str | None = None):
        if model_key:
            self.model = models.get(model_key)
        else:
            options = [m for m in models.registry().values() if m.engine == "asr"]
            self.model = next((m for m in options if m.is_ready()), options[0])
        if self.model.engine != "asr":
            raise StudioError(f"{model_key} không phải model nghe lại")
        self._whisper = None

    def transcribe(self, path: Path, lang: str | None) -> tuple[str, str]:
        """Return the text and the language code.

        Unusual names are deliberately not passed as hints: that made Whisper loop on one word.
        """
        if self._whisper is None:
            import ctranslate2
            from faster_whisper import WhisperModel

            ctranslate2.set_log_level(logging.ERROR)

            self._whisper = WhisperModel(
                str(self.model.require()),
                device=os.environ.get("VOICE_STUDIO_ASR_DEVICE") or "cpu",
                compute_type="int8",
            )
        segments, info = self._whisper.transcribe(
            str(path),
            language=lang,
            beam_size=1,
            # Whisper sometimes gets stuck repeating one word. It then retries at the next value.
            temperature=[0.0, 0.2, 0.4, 0.6],
            condition_on_previous_text=False,
        )
        return " ".join(s.text.strip() for s in segments), info.language

    def unload(self) -> None:
        self._whisper = None
        gc.collect()
