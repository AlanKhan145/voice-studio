import shutil

import numpy as np
import pytest
import soundfile as sf
from typer.testing import CliRunner

from voice_studio import voices
from voice_studio.cli import app
from voice_studio.config import StudioError


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICE_STUDIO_VOICES", str(tmp_path / "voices"))
    return lambda *args: CliRunner().invoke(app, [str(a) for a in args])


def add(run, source, *extra):
    words = ("--consent", "Giọng của tôi", "--transcript", "Xin chào", "--lang", "vi")
    return run("voices", "add", "giang-vien", source, *words, *extra)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_add_voice_from_a_file(run, tmp_path):
    source = tmp_path / "bai giảng.wav"
    sf.write(source, 0.1 * np.sin(np.arange(16000 * 10) / 10), 16000)
    assert add(run, source, "--start", 1, "--end", 8).exit_code == 0
    voice = voices.load("giang-vien")
    assert (voice.transcript, voice.consent) == ("Xin chào", "Giọng của tôi")
    assert sf.info(voice.sample).duration == pytest.approx(7, abs=0.05)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_rejected_sample_leaves_nothing_behind(run, tmp_path):
    source = tmp_path / "ngan.wav"
    sf.write(source, 0.1 * np.sin(np.arange(16000) / 10), 16000)
    for path, message in ((tmp_path / "khong-co.mp4", "Không tìm thấy"), (source, "3s")):
        error = add(run, path).exception
        assert isinstance(error, StudioError) and message in str(error)
        assert not (tmp_path / "voices/giang-vien").exists()


def test_new_course_can_be_checked(run, tmp_path):
    assert run("course", "new", tmp_path / "khoa").exit_code == 0
    checked = run("course", "check", tmp_path / "khoa")
    assert checked.exit_code == 0 and "Bài 1: Giới thiệu" in checked.output
