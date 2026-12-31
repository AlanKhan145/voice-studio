"""Speak a piece of text, listen back, and try again when words are wrong.

Work goes in rounds: speak everything, then listen to everything, then re-read what was wrong.
That way the voice model and Whisper never have to share memory on a small machine.

Every take is cached under a hash of everything that affects it. An interrupted run therefore
continues where it stopped, and editing one sentence only re-records that sentence.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import psutil
import soundfile as sf

from .asr import Listener
from .audio import trim_silence
from .config import StudioError
from .engines import Engine
from .text import to_spoken, word_error_rate
from .voices import Voice

# Keep both models loaded only when this much memory would still be left for everything else.
HEADROOM_GB = 4


def _free_gb() -> float:
    return psutil.virtual_memory().available / 1e9


@dataclass(frozen=True)
class Take:
    path: Path
    seed: int
    error: float  # share of wrong words, 0 when not checked
    heard: str

    def audio(self) -> tuple[np.ndarray, int]:
        return sf.read(self.path, dtype="float32")


@dataclass
class Narrator:
    engine: Engine
    lang: str
    cache: Path
    voice: Voice | None = None
    style: str = "natural"
    listener: Listener | None = None
    pronunciation: dict[str, str] = field(default_factory=dict)
    tries: int = 3
    max_error: float = 0.12
    force: bool = False  # skip the memory check
    _loaded: bool = False

    def __post_init__(self):
        if self.lang not in self.engine.languages:
            raise StudioError(
                f"Engine {self.engine.name} không đọc được ngôn ngữ {self.lang!r}. "
                "Tiếng Việt cần engine mlx (Mac) hoặc voxcpm (GPU NVIDIA)."
            )

    def spoken(self, text: str) -> str:
        spoken = to_spoken(text, self.lang, self.pronunciation)
        if not any(c.isalnum() for c in spoken):
            raise StudioError(f"Không có gì để đọc trong: {text!r}")
        return spoken

    def render(self, texts: list[str], log: Callable[[str], None] = lambda _: None) -> list[Take]:
        """Read every text, keeping for each the first correct take or the best one found."""
        wanted = [self.spoken(text) for text in texts]
        best: dict[int, Take] = {}
        todo = list(range(len(wanted)))
        for seed in range(1, (self.tries if self.listener else 1) + 1):
            takes = self.takes([wanted[i] for i in todo], seed, log)
            for i, take in zip(todo, takes, strict=True):
                if i not in best or take.error < best[i].error:
                    best[i] = take
            todo = [i for i in todo if best[i].error > self.max_error]
            if not todo:
                break
            if self.listener and seed < self.tries:
                log(f"    {len(todo)} đoạn lệch lời, đọc lại (lần {seed + 1}/{self.tries})")
        return [best[i] for i in range(len(wanted))]

    def takes(
        self, spoken: list[str], seed: int, log: Callable[[str], None] = lambda _: None
    ) -> list[Take]:
        """Speak all texts with one seed, then check them all."""
        paths = []
        for index, text in enumerate(spoken, 1):
            path = self.cache / f"{self._key(text, seed)}.wav"
            if not path.exists():
                self._speak(text, seed, path)
                log(f"    đọc {index}/{len(spoken)} {sf.info(path).duration:5.1f}s  {text[:60]}")
            paths.append(path)
        return [
            Take(path, seed, *self._check(path, text))
            for path, text in zip(paths, spoken, strict=True)
        ]

    def _speak(self, text: str, seed: int, path: Path) -> None:
        self._load_engine()
        samples = self.engine.speak(text, self.voice, self.style, seed)
        samples = trim_silence(samples, self.engine.sample_rate)
        self.cache.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".partial")
        sf.write(partial, samples, self.engine.sample_rate, format="WAV", subtype="FLOAT")
        os.replace(partial, path)

    def _check(self, path: Path, spoken: str) -> tuple[float, str]:
        seconds = sf.info(path).duration
        if seconds < 0.1:
            return 1.0, ""
        # Far too fast or slow means words were skipped or the model rambled.
        pace = len(spoken) / seconds
        odd = 1.0 if len(spoken) > 20 and not 5 <= pace <= 32 else 0.0
        if self.listener is None:
            return odd, ""
        note = path.with_suffix(f".{self.listener.model.key}.json")
        if note.exists():
            heard = json.loads(note.read_text(encoding="utf-8"))["heard"]
        else:
            if self._loaded and _free_gb() < self.listener.model.memory_gb + HEADROOM_GB:
                self.engine.unload()
                self._loaded = False
            heard, _ = self.listener.transcribe(path, self.lang)
            note.write_text(json.dumps({"heard": heard}, ensure_ascii=False), encoding="utf-8")
        said = to_spoken(heard, self.lang, self.pronunciation)
        return word_error_rate(spoken, said, self.lang) + odd, heard

    def _key(self, spoken: str, seed: int) -> str:
        voice = self.voice.fingerprint if self.voice else ""
        parts = [self.engine.name, self.engine.model.revision, voice, self.style, spoken, seed]
        return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:24]

    def _load_engine(self) -> None:
        if self._loaded:
            return
        model = self.engine.model
        model.require()
        if self.listener and _free_gb() < model.memory_gb + HEADROOM_GB:
            self.listener.unload()
        free = _free_gb()
        on_gpu = self.engine.name == "voxcpm"
        if not self.force and not on_gpu and free < model.memory_gb:
            raise StudioError(
                f"{model.key} cần khoảng {model.memory_gb}GB RAM, máy đang trống {free:.1f}GB. "
                "Đóng bớt ứng dụng nặng, hoặc thêm --force nếu bạn chấp nhận máy chạy chậm."
            )
        self.engine.load()
        self._loaded = True
