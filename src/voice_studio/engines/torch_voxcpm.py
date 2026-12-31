"""VoxCPM2 on PyTorch, meant for NVIDIA GPUs."""

from __future__ import annotations

import gc
import os

import numpy as np

from ..models import Model
from ..voices import Voice
from . import VOXCPM2_LANGUAGES, voxcpm_prompt


class TorchVoxCPM:
    name = "voxcpm"
    languages = VOXCPM2_LANGUAGES
    max_chars = 300
    sample_rate = 48000

    def __init__(self, model: Model):
        self.model = model
        self._tts = None

    def load(self) -> None:
        from voxcpm import VoxCPM

        self._tts = VoxCPM.from_pretrained(
            str(self.model.require()),
            load_denoiser=False,
            device=os.environ.get("VOICE_STUDIO_DEVICE") or None,
        )
        self.sample_rate = self._tts.tts_model.sample_rate

    def unload(self) -> None:
        import torch

        self._tts = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def speak(self, text: str, voice: Voice | None, style: str, seed: int) -> np.ndarray:
        text, continue_sample = voxcpm_prompt(text, voice, style)
        extra = {"reference_wav_path": str(voice.sample)} if voice else {}
        if continue_sample:
            extra |= {"prompt_wav_path": str(voice.sample), "prompt_text": voice.transcript}
        audio = self._tts.generate(text=text, seed=seed, **extra)
        return np.asarray(audio, dtype=np.float32).reshape(-1)
