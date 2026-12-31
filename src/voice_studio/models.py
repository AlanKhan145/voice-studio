"""Model registry and downloads from the Hugging Face Hub."""

from __future__ import annotations

import json
import os
import shutil
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .config import StudioError, models_dir

_MARKER = ".voice-studio.json"


@dataclass(frozen=True)
class Model:
    key: str
    repo: str
    revision: str
    files: list[str]
    size_gb: float
    memory_gb: float
    license: str
    engine: str
    note: str = ""
    optional: bool = False

    @property
    def path(self) -> Path:
        return models_dir() / self.key

    def is_ready(self) -> bool:
        """True when every file of the pinned revision is present and complete."""
        try:
            marker = json.loads((self.path / _MARKER).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return marker.get("revision") == self.revision and all(
            (self.path / name).is_file() and (self.path / name).stat().st_size == size
            for name, size in marker["files"].items()
        )

    def require(self) -> Path:
        if not self.is_ready():
            raise StudioError(
                f"Chưa có model {self.key}. Chạy: voice-studio models download {self.key}"
            )
        return self.path


def registry() -> dict[str, Model]:
    data = tomllib.loads((Path(__file__).parent / "models.toml").read_text(encoding="utf-8"))
    return {key: Model(key=key, **value) for key, value in data.items()}


def get(key: str) -> Model:
    models = registry()
    if key not in models:
        raise StudioError(f"Không có model {key!r}. Các model: {', '.join(models)}")
    return models[key]


def for_engine(engine: str) -> list[Model]:
    """Models a machine needs for one engine: the engine's own plus the speech checker."""
    return [m for m in registry().values() if m.engine in (engine, "asr") and not m.optional]


def download(model: Model, log: Callable[[str], None] = print, attempts: int = 5) -> Path:
    """Fetch the pinned revision. Interrupted downloads continue where they stopped."""
    if model.is_ready():
        log(f"✓ {model.key}: đã có sẵn")
        return model.path

    # Must be set before huggingface_hub is imported: a stalled connection then raises and retries.
    os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "30")
    from huggingface_hub import snapshot_download

    model.path.mkdir(parents=True, exist_ok=True)
    have = sum(f.stat().st_size for f in model.path.rglob("*") if f.is_file())
    free = shutil.disk_usage(model.path).free
    if free + have < model.size_gb * 1.1e9:
        raise StudioError(
            f"Ổ chứa {model.path} chỉ còn {free / 1e9:.1f}GB, model {model.key} cần "
            f"{model.size_gb}GB. Đặt VOICE_STUDIO_MODELS trong .env sang ổ khác."
        )

    log(f"↓ {model.key}: {model.repo} (~{model.size_gb}GB, giấy phép {model.license})")
    for attempt in range(1, attempts + 1):
        try:
            snapshot_download(
                model.repo,
                revision=model.revision,
                allow_patterns=model.files,
                local_dir=model.path,
            )
            break
        except Exception as error:
            if attempt == attempts:
                raise StudioError(f"Tải {model.key} thất bại: {error}") from error
            wait = 5 * attempt
            log(f"  Lỗi mạng ({type(error).__name__}), thử lại sau {wait}s…")
            time.sleep(wait)

    files = {
        str(f.relative_to(model.path)): f.stat().st_size
        for f in model.path.rglob("*")
        if f.is_file() and f.name != _MARKER and ".cache" not in f.relative_to(model.path).parts
    }
    marker = {"repo": model.repo, "revision": model.revision, "files": files}
    (model.path / _MARKER).write_text(json.dumps(marker, indent=2), encoding="utf-8")
    log(f"✓ {model.key}: xong")
    return model.path
