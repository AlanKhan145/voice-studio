"""Turn a folder of Markdown lessons into MP3, subtitles and a chaptered M4B."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, fields
from pathlib import Path

import numpy as np
import soundfile as sf

from . import audio
from .config import StudioError
from .narrator import Narrator
from .text import (
    Chunk,
    chunk_blocks,
    parse_markdown,
    split_front_matter,
    split_long,
    split_sentences,
)

CHARS_PER_SECOND = 14  # typical teaching pace, only used for estimates


@dataclass(frozen=True)
class Course:
    folder: Path
    title: str
    lang: str
    voice: str
    author: str = ""
    style: str = "natural"
    loudness: float = -19.0  # LUFS for mono speech
    pronunciation: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, folder: Path) -> Course:
        path = folder / "course.toml"
        if not path.exists():
            raise StudioError(
                f"Không thấy {path}. Tạo khoá học mới: voice-studio course new <thư mục>"
            )
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as error:
            raise StudioError(f"{path} sai cú pháp: {error}") from error
        known = {f.name for f in fields(cls)} - {"folder"}
        if unknown := set(data) - known:
            raise StudioError(f"{path}: không hiểu mục {', '.join(sorted(unknown))}")
        if missing := {"title", "lang", "voice"} - set(data):
            raise StudioError(f"{path}: thiếu mục {', '.join(sorted(missing))}")
        return cls(folder=folder, **data)

    @property
    def output(self) -> Path:
        return self.folder / "output"

    @property
    def build(self) -> Path:
        return self.folder / "build"

    def lessons(self) -> list[Lesson]:
        files = sorted(
            (p for p in (self.folder / "lessons").rglob("*") if p.suffix in (".md", ".txt")),
            key=lambda p: [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", str(p))],
        )
        if not files:
            raise StudioError(
                f"Chưa có bài nào trong {self.folder / 'lessons'} (file .md hoặc .txt)"
            )
        return [Lesson.load(path, self.folder / "lessons") for path in files]


@dataclass(frozen=True)
class Lesson:
    slug: str
    title: str
    source: str

    @classmethod
    def load(cls, path: Path, base: Path) -> Lesson:
        meta, body = split_front_matter(path.read_text(encoding="utf-8-sig").replace("\r\n", "\n"))
        heading = re.search(r"^#\s+(.+)$", body, re.M)
        title = meta.get("title") or (heading[1].strip() if heading else path.stem)
        slug = "-".join(path.relative_to(base).with_suffix("").parts)
        return cls(slug, title, body)

    def chunks(self, limit: int) -> list[Chunk]:
        return chunk_blocks(parse_markdown(self.source), limit)


@dataclass(frozen=True)
class Problem:
    lesson: str
    at: float
    text: str
    heard: str
    error: float
    serious: bool  # still over the limit after every retry


@dataclass
class Result:
    seconds: float = 0.0
    files: list[Path] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)


def say(
    narrator: Narrator, source: str, out: Path, takes: int
) -> Iterator[tuple[int, Path, float]]:
    """Read a short text. With several takes, each is a different reading to choose from."""
    chunks = chunk_blocks(parse_markdown(source), narrator.engine.max_chars)
    if not chunks:
        raise StudioError("Không có nội dung để đọc")
    out.parent.mkdir(parents=True, exist_ok=True)
    for index in range(1, takes + 1):
        path = out if takes == 1 else out.with_stem(f"{out.stem}-{index}")
        if takes == 1:
            read = narrator.render([chunk.text for chunk in chunks])
        else:
            read = narrator.takes([narrator.spoken(chunk.text) for chunk in chunks], seed=index)
        pieces, worst, rate = [], 0.0, narrator.engine.sample_rate
        for chunk, take in zip(chunks, read, strict=True):
            samples, rate = take.audio()
            worst = max(worst, take.error)
            pieces += [audio.level(samples, rate), audio.room_tone(chunk.pause, rate)]
        raw, wav = path.with_suffix(".raw.wav"), path.with_suffix(".wav")
        sf.write(raw, np.concatenate([audio.room_tone(0.15, rate), *pieces]), rate, subtype="FLOAT")
        audio.apply_loudness(raw, wav, lufs=-19)
        raw.unlink()
        if path.suffix.lower() == ".mp3":
            audio.encode_mp3(wav, path, path.stem, "", "", index)
            wav.unlink()
        yield index, path, worst


def build(
    course: Course, narrator: Narrator, only: str | None = None, log: Callable[[str], None] = print
) -> Result:
    lessons = course.lessons()
    chosen = [x for x in lessons if only is None or only in x.slug]
    if not chosen:
        raise StudioError(f"Không có bài nào khớp {only!r}: {', '.join(x.slug for x in lessons)}")
    course.output.mkdir(parents=True, exist_ok=True)
    course.build.mkdir(parents=True, exist_ok=True)

    result, parts = Result(), []
    for number, lesson in enumerate(chosen, 1):
        chunks = lesson.chunks(narrator.engine.max_chars)
        if not chunks:
            log(f"[{number}/{len(chosen)}] {lesson.title}: không có nội dung để đọc, bỏ qua")
            continue
        log(f"[{number}/{len(chosen)}] {lesson.title} ({len(chunks)} đoạn)")
        wav, seconds = _build_lesson(course, lesson, chunks, narrator, result, log)
        track = lessons.index(lesson) + 1
        mp3 = course.output / f"{lesson.slug}.mp3"
        audio.encode_mp3(wav, mp3, lesson.title, course.title, course.author, track)
        result.files += [mp3, mp3.with_suffix(".srt")]
        result.seconds += seconds
        parts.append((lesson.title, wav))

    if only is None and parts:
        book = course.output / f"{course.folder.resolve().name}.m4b"
        audio.encode_m4b(parts, book, course.title, course.author)
        result.files.append(book)
    report = course.output / "report.md"
    report.write_text(_report(course, result), encoding="utf-8")
    result.files.append(report)
    return result


def _build_lesson(course, lesson, chunks, narrator, result, log) -> tuple[Path, float]:
    rate = narrator.engine.sample_rate
    pieces, cues, clock = [audio.room_tone(0.3, rate)], [], 0.3
    takes = narrator.render([chunk.text for chunk in chunks], log)
    for chunk, take in zip(chunks, takes, strict=True):
        samples, rate = take.audio()
        length = len(samples) / rate
        if take.error > 0:
            result.problems.append(
                Problem(
                    lesson.title,
                    clock,
                    chunk.text,
                    take.heard,
                    take.error,
                    take.error > narrator.max_error,
                )
            )
        cues += _cues(chunk.text, clock, length)
        pieces += [audio.level(samples, rate), audio.room_tone(chunk.pause, rate)]
        clock += length + chunk.pause

    raw = course.build / f"{lesson.slug}.raw.wav"
    wav = course.build / f"{lesson.slug}.wav"
    sf.write(raw, np.concatenate(pieces), rate, subtype="FLOAT")
    audio.apply_loudness(raw, wav, course.loudness)
    raw.unlink()
    (course.output / f"{lesson.slug}.srt").write_text(_srt(cues), encoding="utf-8")
    return wav, clock


def _cues(text: str, start: float, length: float) -> list[tuple[float, float, str]]:
    """Split a chunk into subtitle lines, timed by their share of the characters."""
    lines = [part for s in split_sentences(text) for part in split_long(s, 84)]
    total, cues = sum(map(len, lines)), []
    for line in lines:
        end = start + length * len(line) / total
        cues.append((start, end, line))
        start = end
    return cues


def _stamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def _srt(cues) -> str:
    return "\n".join(
        f"{i}\n{_stamp(start)} --> {_stamp(end)}\n{line}\n"
        for i, (start, end, line) in enumerate(cues, 1)
    )


def _report(course: Course, result: Result) -> str:
    lines = [f"# {course.title}", "", f"Tổng thời lượng: {result.seconds / 60:.1f} phút"]
    groups = [
        ("Nên nghe lại", [p for p in result.problems if p.serious]),
        ("Lệch nhẹ, có thể do máy nghe nhầm", [p for p in result.problems if not p.serious]),
    ]
    for heading, problems in groups:
        if not problems:
            continue
        lines += ["", f"## {heading} ({len(problems)} đoạn)", ""]
        for p in problems:
            lines += [
                f"- **{p.lesson}**, {int(p.at // 60)}:{int(p.at % 60):02} (lệch {p.error:.0%})",
                f"  - Kịch bản: {p.text}",
                f"  - Máy nghe được: {p.heard or '(không rõ)'}",
            ]
    if not result.problems:
        lines += ["", "Máy nghe lại khớp hoàn toàn với kịch bản."]
    return "\n".join(lines) + "\n"
