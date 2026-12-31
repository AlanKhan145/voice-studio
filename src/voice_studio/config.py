"""Paths and settings, read from the environment or a .env file."""

from __future__ import annotations

import os
from pathlib import Path


class StudioError(Exception):
    """A problem the user can fix. The CLI prints the message without a traceback."""


def _project_root() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root if (root / "pyproject.toml").exists() else Path.cwd()


ROOT = _project_root()


def load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines. Variables that are already set win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_dotenv(ROOT / ".env")


def models_dir() -> Path:
    return Path(os.environ.get("VOICE_STUDIO_MODELS") or ROOT / "models").expanduser()


def voices_dir() -> Path:
    return Path(os.environ.get("VOICE_STUDIO_VOICES") or ROOT / "voices").expanduser()
