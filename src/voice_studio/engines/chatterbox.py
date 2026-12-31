"""Chatterbox: expressive English cloning that also runs on a CPU."""

from __future__ import annotations

import gc
import os

import numpy as np

from ..config import StudioError
from ..models import Model
from ..voices import Voice

# style -> (exaggeration, cfg_weight, temperature)
_STYLES = {"calm": (0.5, 0.5, 0.8), "natural": (0.65, 0.4, 0.8), "lively": (0.8, 0.3, 0.85)}


class Chatterbox:
    name = "chatterbox"
    languages = frozenset({"en"})
    max_chars = 280
    sample_rate = 24000

    def __init__(self, model: Model):
        self.model = model
        self._tts = None
        self._voice: str | None = None

    def load(self) -> None:
        import torch
        from chatterbox.tts import ChatterboxTTS

        # On Apple Silicon the CPU was about 15x faster than MPS for this model (see docs).
        device = os.environ.get("VOICE_STUDIO_DEVICE") or (
            "cuda" if torch.cuda.is_available() else "cpu"
        )
        self._tts = ChatterboxTTS.from_local(self.model.require(), device)
        self._default_voice = self._tts.conds

    def unload(self) -> None:
        import torch

        self._tts = self._default_voice = self._voice = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def speak(self, text: str, voice: Voice | None, style: str, seed: int) -> np.ndarray:
        import torch

        if style not in _STYLES:
            raise StudioError(f"Chatterbox chỉ có các kiểu đọc: {', '.join(_STYLES)}")
        exaggeration, cfg_weight, temperature = _STYLES[style]
        wanted = voice.name if voice else ""
        if wanted != self._voice:
            if voice:
                self._tts.prepare_conditionals(str(voice.sample), exaggeration=exaggeration)
            else:
                self._tts.conds = self._default_voice
            self._voice = wanted
        torch.manual_seed(seed)
        np.random.seed(seed)
        audio = self._tts.generate(
            text, exaggeration=exaggeration, cfg_weight=cfg_weight, temperature=temperature
        )
        return audio.squeeze(0).cpu().numpy().astype(np.float32)
