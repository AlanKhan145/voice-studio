import json
import shutil
import subprocess

import pytest

from voice_studio import course, voices
from voice_studio import narrator as narrator_module
from voice_studio.config import StudioError
from voice_studio.narrator import Narrator

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "khoa-hoc"
    (root / "lessons").mkdir(parents=True)
    (root / "course.toml").write_text(
        'title = "Khoá = thử; #1"\nlang = "vi"\nvoice = "giang-vien"\n', encoding="utf-8"
    )
    (root / "lessons/2-hai.md").write_text(
        "# Bài hai\n\nCâu đầu. Câu cuối cùng của bài.", encoding="utf-8"
    )
    (root / "lessons/10-muoi.md").write_text(
        "---\ntitle: Bài mười\n---\nKết thúc khoá học.", encoding="utf-8"
    )
    return root


def narrator(engine, listener, voice, data, **extra):
    return Narrator(engine, "vi", data.build / "takes", voice=voice, listener=listener, **extra)


def test_voice_round_trip(voice):
    assert voices.load("giang-vien") == voice
    with pytest.raises(StudioError):
        voices.load("../secret")


def test_lessons_are_sorted_by_number(folder):
    assert [x.title for x in course.Course.load(folder).lessons()] == ["Bài hai", "Bài mười"]


def test_course_rejects_unknown_settings(folder):
    (folder / "course.toml").write_text('title = "x"\nlang = "vi"\nvoice = "a"\nvoise = "b"\n')
    with pytest.raises(StudioError, match="voise"):
        course.Course.load(folder)


@needs_ffmpeg
def test_build_writes_everything_and_resumes(folder, engine, listener, voice):
    data = course.Course.load(folder)
    result = course.build(data, narrator(engine, listener(engine), voice, data), log=lambda _: None)
    assert {f.name for f in result.files} == {
        "2-hai.mp3", "2-hai.srt", "10-muoi.mp3", "10-muoi.srt", "khoa-hoc.m4b", "report.md",
    }  # fmt: skip
    assert all(f.stat().st_size for f in result.files)
    assert not result.problems

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_chapters", "-show_format", "-of", "json",
         data.output / "khoa-hoc.m4b"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    info = json.loads(probe.stdout)
    assert [c["tags"]["title"] for c in info["chapters"]] == ["Bài hai", "Bài mười"]
    assert info["format"]["tags"]["title"] == "Khoá = thử; #1"
    assert float(info["chapters"][-1]["end_time"]) == pytest.approx(result.seconds, abs=0.2)
    assert float(info["format"]["duration"]) == pytest.approx(result.seconds, abs=0.2)

    # A second run speaks nothing. Editing one lesson only re-reads the changed text.
    engine.spoken.clear()
    course.build(data, narrator(engine, listener(engine), voice, data), log=lambda _: None)
    assert engine.spoken == []
    (folder / "lessons/10-muoi.md").write_text("Nội dung mới hoàn toàn.", encoding="utf-8")
    course.build(data, narrator(engine, listener(engine), voice, data), log=lambda _: None)
    assert [text for text, _ in engine.spoken] == ["Nội dung mới hoàn toàn."]


def test_only_the_wrong_take_is_read_again(tmp_path, engine, listener, voice):
    ear = listener(
        engine, lambda text, seed: text if seed == 2 or "Đúng" in text else "sai hết rồi"
    )
    reader = Narrator(engine, "vi", tmp_path, voice=voice, listener=ear)
    takes = reader.render(["Đúng ngay từ đầu.", "Câu này phải đọc lại."])
    assert [(t.seed, t.error) for t in takes] == [(1, 0), (2, 0)]
    assert [seed for _, seed in engine.spoken] == [1, 1, 2]


def test_small_machine_never_holds_both_models(tmp_path, engine, listener, voice, monkeypatch):
    monkeypatch.setattr(narrator_module, "_free_gb", lambda: 0.8)
    ear = listener(engine)
    with pytest.raises(StudioError, match="RAM"):
        Narrator(engine, "vi", tmp_path, voice=voice, listener=ear).render(["Một câu."])
    reader = Narrator(engine, "vi", tmp_path, voice=voice, listener=ear, force=True)
    reader.render(["Một câu.", "Hai câu."])
    assert engine.events == ["load", "unload", "listen", "listen"]


@needs_ffmpeg
def test_persistent_mistakes_are_reported(folder, engine, listener, voice):
    data = course.Course.load(folder)
    ear = listener(engine, hear=lambda text, seed: "nghe không ra")
    result = course.build(
        data, narrator(engine, ear, voice, data, tries=2), "muoi", log=lambda _: None
    )
    assert [(p.text, p.serious) for p in result.problems] == [("Kết thúc khoá học.", True)]
    assert {seed for _, seed in engine.spoken} == {1, 2}
    report = (data.output / "report.md").read_text(encoding="utf-8")
    assert "Kết thúc khoá học." in report and "nghe không ra" in report


@needs_ffmpeg
def test_one_wrong_tone_is_mentioned_without_reading_again(folder, engine, listener, voice):
    data = course.Course.load(folder)
    line = "Bạn có thể ghi câu đó vào lề sách, hoặc vào cuốn sổ nhỏ."
    (folder / "lessons/10-muoi.md").write_text(line, encoding="utf-8")
    ear = listener(engine, lambda text, seed: text.replace("lề", "lệ"))
    result = course.build(data, narrator(engine, ear, voice, data), "muoi", log=lambda _: None)
    assert [(p.text, p.serious) for p in result.problems] == [(line, False)]
    assert len(engine.spoken) == 1
    assert "Lệch nhẹ" in (data.output / "report.md").read_text(encoding="utf-8")


def test_unsupported_language_is_refused(tmp_path, engine):
    with pytest.raises(StudioError, match="'ja'"):
        Narrator(engine, "ja", tmp_path)


@needs_ffmpeg
def test_say_makes_one_file_per_take(tmp_path, engine):
    reader = Narrator(engine, "vi", tmp_path / "cache")
    made = list(course.say(reader, "Xin chào các bạn.", tmp_path / "chao.mp3", takes=2))
    assert [path.name for _, path, _ in made] == ["chao-1.mp3", "chao-2.mp3"]
    assert sorted(p.name for p in tmp_path.glob("chao*")) == ["chao-1.mp3", "chao-2.mp3"]
