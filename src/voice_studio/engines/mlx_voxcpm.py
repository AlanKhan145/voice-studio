"""VoxCPM2 on Apple Silicon through MLX."""

from __future__ import annotations

import gc
import os

import numpy as np

from ..models import Model
from ..voices import Voice
from . import VOXCPM2_LANGUAGES, voxcpm_prompt


class MlxVoxCPM:
    name = "mlx"
    languages = VOXCPM2_LANGUAGES
    max_chars = 300
    sample_rate = 48000

    def __init__(self, model: Model):
        self.model = model
        self._tts = None

    def load(self) -> None:
        # transformers warns that it does not know this model type, which is expected here.
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        import mlx.core as mx
        from mlx_audio.tts.utils import load

        # MLX keeps freed buffers by default, which can push a 16GB Mac into heavy swapping.
        mx.set_cache_limit(256 * 1024**2)
        self._tts = load(self.model.require())

    def unload(self) -> None:
        import mlx.core as mx

        self._tts = None
        gc.collect()
        mx.clear_cache()

    def speak(self, text: str, voice: Voice | None, style: str, seed: int) -> np.ndarray:
        import mlx.core as mx

        text, continue_sample = voxcpm_prompt(text, voice, style)
        extra = {"ref_audio": str(voice.sample)} if voice else {}
        if continue_sample:
            extra |= {"prompt_audio": str(voice.sample), "prompt_text": voice.transcript + " "}
        mx.random.seed(seed)
        # 6.25 audio tokens per second: allow slow speech, but stop a runaway take.
        limit = 40 + len(text)
        result = next(iter(self._tts.generate(text=text, max_tokens=limit, **extra)))
        audio = np.array(result.audio.astype(mx.float32)).reshape(-1)
        mx.clear_cache()
        return audio
