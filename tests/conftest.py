import numpy as np
import pytest

from voice_studio import models, narrator, voices


class FakeEngine:
    """Speaks a tone whose length follows the text, so tests need no model."""

    name = "fake"
    languages = frozenset({"vi", "en"})
    max_chars = 120
    sample_rate = 24000

    def __init__(self):
        self.model = models.get("whisper-small")
        self.spoken: list[tuple[str, int]] = []
        self.unheard: list[tuple[str, int]] = []
        self.events: list[str] = []

    def load(self):
        self.events.append("load")

    def unload(self):
        self.events.append("unload")

    def speak(self, text, voice, style, seed):
        self.spoken.append((text, seed))
        self.unheard.append((text, seed))
        t = np.arange(int(len(text) / 14 * self.sample_rate)) / self.sample_rate
        return (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class FakeListener:
    """Hears `hear(text, seed)` for each take, in the order they were spoken."""

    model = models.get("whisper-small")

    def __init__(self, engine, hear=lambda text, seed: text):
        self.engine, self.hear = engine, hear

    def transcribe(self, path, lang):
        self.engine.events.append("listen")
        return self.hear(*self.engine.unheard.pop(0)), lang

    def unload(self):
        pass


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setattr(models.Model, "require", lambda self: self.path)
    monkeypatch.setattr(narrator, "_free_gb", lambda: 64)
    return FakeEngine()


@pytest.fixture
def listener():
    return FakeListener


@pytest.fixture
def voice(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICE_STUDIO_VOICES", str(tmp_path / "voices"))
    v = voices.Voice("giang-vien", "vi", 'Xin chào "cả lớp".', "Giọng thử nghiệm")
    v.folder.mkdir(parents=True)
    v.sample.write_bytes(b"sample")
    v.save()
    return v
