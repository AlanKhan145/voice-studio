"""Saved voices: a short clean sample, its transcript, and who agreed to its use."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .config import StudioError, voices_dir


@dataclass(frozen=True)
class Voice:
    name: str
    lang: str
    transcript: str
    consent: str

    @property
    def folder(self) -> Path:
        return voices_dir() / self.name

    @property
    def sample(self) -> Path:
        return self.folder / "ref.wav"

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(self.sample.read_bytes() + self.transcript.encode()).hexdigest()[:16]

    def save(self) -> None:
        fields = {
            "lang": self.lang,
            "transcript": self.transcript,
            "consent": self.consent,
            "created": date.today().isoformat(),
        }
        # A JSON string is also a valid TOML basic string.
        lines = [
            f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in fields.items()
        ]
        (self.folder / "voice.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_name(name: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
        raise StudioError(
            "Tên giọng chỉ gồm chữ thường không dấu, số, dấu - và _. Ví dụ: giang-vien"
        )
    return name


def load(name: str) -> Voice:
    path = voices_dir() / check_name(name) / "voice.toml"
    if not path.exists():
        known = ", ".join(v.name for v in list_all()) or "chưa có giọng nào"
        raise StudioError(f"Không có giọng {name!r} ({known}). Thêm bằng: voice-studio voices add")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Voice(name, data["lang"], data["transcript"], data["consent"])


def list_all() -> list[Voice]:
    return [load(path.parent.name) for path in sorted(voices_dir().glob("*/voice.toml"))]
