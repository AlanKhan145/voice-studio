import json
import re

import pytest

from voice_studio import models
from voice_studio.config import StudioError


def test_registry_pins_full_commit_hashes():
    for model in models.registry().values():
        assert re.fullmatch(r"[0-9a-f]{40}", model.revision), model.key
        assert model.files and model.license


@pytest.mark.parametrize("engine", ["chatterbox", "mlx", "voxcpm"])
def test_each_engine_downloads_one_voice_model_and_one_checker(engine):
    assert [m.engine for m in models.for_engine(engine)] == [engine, "asr"]


def test_ready_only_when_complete(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICE_STUDIO_MODELS", str(tmp_path))
    model = models.get("whisper-small")
    assert not model.is_ready()
    model.path.mkdir()
    (model.path / "model.bin").write_bytes(b"12345")
    marker = {"revision": model.revision, "files": {"model.bin": 5}}
    (model.path / ".voice-studio.json").write_text(json.dumps(marker))
    assert model.is_ready()
    (model.path / "model.bin").write_bytes(b"123")
    assert not model.is_ready()
    with pytest.raises(StudioError, match="models download whisper-small"):
        model.require()


def test_download_retries_then_records_revision(tmp_path, monkeypatch):
    import huggingface_hub

    monkeypatch.setenv("VOICE_STUDIO_MODELS", str(tmp_path))
    monkeypatch.setattr(models.time, "sleep", lambda _: None)
    monkeypatch.setattr(models.shutil, "disk_usage", lambda _: type("U", (), {"free": 1e12}))
    calls = []

    def fake(repo, revision, allow_patterns, local_dir):
        calls.append(revision)
        if len(calls) == 1:
            raise ConnectionError("đứt mạng")
        (local_dir / "model.bin").write_bytes(b"ok")

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake)
    model = models.get("whisper-small")
    models.download(model, log=lambda _: None)
    assert calls == [model.revision] * 2
    assert model.is_ready()


def test_download_refuses_a_full_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICE_STUDIO_MODELS", str(tmp_path))
    monkeypatch.setattr(models.shutil, "disk_usage", lambda _: type("U", (), {"free": 1e6}))
    with pytest.raises(StudioError, match="VOICE_STUDIO_MODELS"):
        models.download(models.get("whisper-small"), log=lambda _: None)
