"""Text-to-speech engines. Each environment has exactly one installed."""

from __future__ import annotations

import os
from importlib import import_module
from importlib.util import find_spec
from typing import Protocol

import numpy as np

from .. import models
from ..config import StudioError
from ..voices import Voice

STYLES = ("natural", "calm", "lively")

# engine name -> (package that proves it is installed, module, class)
_ENGINES = {
    "mlx": ("mlx_audio", "mlx_voxcpm", "MlxVoxCPM"),
    "voxcpm": ("voxcpm", "torch_voxcpm", "TorchVoxCPM"),
    "chatterbox": ("chatterbox", "chatterbox", "Chatterbox"),
}


class Engine(Protocol):
    name: str
    model: models.Model
    languages: frozenset[str]
    max_chars: int  # longest text spoken in one go
    sample_rate: int

    def load(self) -> None: ...

    def unload(self) -> None: ...

    def speak(self, text: str, voice: Voice | None, style: str, seed: int) -> np.ndarray: ...


def installed() -> list[str]:
    return [name for name, (package, *_) in _ENGINES.items() if find_spec(package)]


def create(name: str | None = None, model_key: str | None = None) -> Engine:
    name = name or os.environ.get("VOICE_STUDIO_ENGINE") or next(iter(installed()), None)
    if name is None:
        raise StudioError("Chưa cài engine nào. Chạy scripts/setup.sh (Windows: scripts/setup.ps1)")
    if name not in _ENGINES:
        raise StudioError(f"Không có engine {name!r}. Chọn: {', '.join(_ENGINES)}")
    if name not in installed():
        raise StudioError(f"Engine {name} chưa được cài. Chạy: uv sync --extra {name}")
    candidates = [m for m in models.registry().values() if m.engine == name]
    if model_key:
        model = models.get(model_key)
        if model not in candidates:
            raise StudioError(f"Model {model_key} không dùng được với engine {name}")
    else:
        # Prefer the default model, but accept a lighter one when only that was downloaded.
        ready = [m for m in candidates if m.is_ready()]
        model = (ready or candidates)[0]
    _, module, cls = _ENGINES[name]
    return getattr(import_module(f".{module}", __package__), cls)(model)


# VoxCPM2 languages, from its model card.
VOXCPM2_LANGUAGES = frozenset(
    {
        "ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "hi", "id", "it", "ja", "km", "ko",
        "lo", "ms", "my", "nl", "no", "pl", "pt", "ru", "sv", "sw", "th", "tl", "tr", "vi", "zh",
    }
)  # fmt: skip

_STYLE_PROMPTS = {
    "calm": "calm, warm, unhurried teacher",
    "lively": "cheerful, energetic, engaging",
}


def voxcpm_prompt(text: str, voice: Voice | None, style: str) -> tuple[str, bool]:
    """Return the text to synthesize and whether to continue from the sample's transcript.

    Continuing from the transcript copies the speaker's own delivery most closely, but VoxCPM2
    ignores style instructions in that mode, so an explicit style turns it off.
    """
    if style == "natural":
        return text, bool(voice and voice.transcript)
    return f"({_STYLE_PROMPTS.get(style, style)}){text}", False
