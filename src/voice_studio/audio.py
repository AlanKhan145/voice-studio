"""Audio helpers built on ffmpeg and numpy. Samples are mono float32."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from .config import StudioError

PEAK_LIMIT = 0.82  # about -1.7 dBFS, leaves room for MP3/AAC encoding


def ffmpeg(*args: str | Path) -> str:
    """Run ffmpeg and return its log."""
    if not shutil.which("ffmpeg"):
        raise StudioError(
            "Chưa có ffmpeg. macOS: brew install ffmpeg | Ubuntu: sudo apt install ffmpeg | "
            "Windows: winget install Gyan.FFmpeg"
        )
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-y", *map(str, args)]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise StudioError(f"ffmpeg lỗi: {result.stderr.strip().splitlines()[-1]}")
    return result.stderr


def loudness(path: Path, filters: str = "anull") -> tuple[float, float]:
    """Integrated loudness (LUFS) and true peak (dBFS)."""
    log = ffmpeg("-i", path, "-af", f"{filters},ebur128=peak=true", "-f", "null", "-")
    summary = log[log.rindex("Summary:") :].split()
    return float(summary[summary.index("I:") + 1]), float(summary[summary.index("Peak:") + 1])


def apply_loudness(source: Path, target: Path, lufs: float, filters: str = "highpass=f=70") -> None:
    """Move to the target loudness with one constant gain, so quiet parts are not pumped up."""
    measured, _ = loudness(source, filters)
    gain = max(-40.0, min(40.0, lufs - measured))
    chain = f"{filters},volume={gain:.2f}dB,alimiter=limit={PEAK_LIMIT}:attack=2:release=60:level=0"
    ffmpeg("-i", source, "-af", chain, "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1", target)


def make_reference(
    source: Path, target: Path, start: float, end: float | None, denoise: bool
) -> float:
    """Extract a voice sample from any audio or video file. Returns its length in seconds."""
    if not source.is_file():
        raise StudioError(f"Không tìm thấy file {source}")
    cut = ["-ss", str(start)] + (["-to", str(end)] if end is not None else [])
    # Keep the sample moderate: a loud, squashed sample makes the clone come out distorted.
    filters = "highpass=f=75" + (",afftdn=nr=6:nf=-45" if denoise else "")
    raw = target.with_suffix(".tmp.wav")
    ffmpeg(*cut, "-i", source, "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_f32le", raw)
    try:
        apply_loudness(raw, target, lufs=-23, filters=filters)
    finally:
        raw.unlink(missing_ok=True)
    return sf.info(target).duration


def trim_silence(samples: np.ndarray, rate: int, floor_db: float = -45.0) -> np.ndarray:
    """Cut leading and trailing silence, then fade the edges so joins do not click."""
    hop = rate // 100
    frames = samples[: len(samples) // hop * hop].reshape(-1, hop)
    if not len(frames):
        return samples
    level = 20 * np.log10(np.sqrt((frames**2).mean(axis=1)) + 1e-9)
    loud = np.flatnonzero(level > floor_db)
    if not len(loud):
        return samples[:0]
    start = max(0, loud[0] * hop - int(0.03 * rate))
    end = min(len(samples), (loud[-1] + 1) * hop + int(0.09 * rate))
    out = samples[start:end].copy()
    fade_in, fade_out = min(int(0.008 * rate), len(out)), min(int(0.03 * rate), len(out))
    out[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)
    out[len(out) - fade_out :] *= np.linspace(1, 0, fade_out, dtype=np.float32)
    return out


def level(samples: np.ndarray, rate: int, target_db: float = -20.0) -> np.ndarray:
    """Even out loudness between takes, by at most 6 dB, so sentences sit at the same volume."""
    hop = rate // 50
    frames = samples[: len(samples) // hop * hop].reshape(-1, hop)
    power = (frames**2).mean(axis=1)
    voiced = power[power > 10 ** (-45 / 10)]
    if not len(voiced):
        return samples
    gain = float(np.clip(target_db - 10 * np.log10(voiced.mean()), -6, 6))
    return samples * np.float32(10 ** (gain / 20))


def room_tone(seconds: float, rate: int) -> np.ndarray:
    """Very quiet noise. Pure digital silence between sentences sounds like a dropout."""
    count = int(seconds * rate)
    if count < 64:
        return np.zeros(max(count, 0), dtype=np.float32)
    noise = np.convolve(np.random.default_rng(0).standard_normal(count), np.ones(24) / 24, "same")
    return (noise * 10 ** (-66 / 20) / noise.std()).astype(np.float32)


def encode_mp3(source: Path, target: Path, title: str, album: str, artist: str, track: int) -> None:
    tags = {"title": title, "album": album, "artist": artist, "track": str(track)}
    meta = [
        part for key, value in tags.items() if value for part in ("-metadata", f"{key}={value}")
    ]
    ffmpeg("-i", source, "-c:a", "libmp3lame", "-b:a", "128k", *meta, target)


def encode_m4b(parts: list[tuple[str, Path]], target: Path, title: str, artist: str) -> None:
    """Join lessons into one audiobook file with a chapter per lesson."""

    def escape(value: str) -> str:
        return "".join("\\" + c if c in "=;#\\\n" else c for c in value)

    meta = [";FFMETADATA1", f"title={escape(title)}", f"artist={escape(artist)}"]
    position = 0
    for name, path in parts:
        length = round(sf.info(path).duration * 1000)
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={position}", f"END={position + length}"]
        meta.append(f"title={escape(name)}")
        position += length

    listing, chapters = target.with_suffix(".list.txt"), target.with_suffix(".meta.txt")
    quoted = (str(path.resolve()).replace("'", "'\\''") for _, path in parts)
    listing.write_text("".join(f"file '{path}'\n" for path in quoted), encoding="utf-8")
    chapters.write_text("\n".join(meta) + "\n", encoding="utf-8")
    try:
        ffmpeg(
            "-f", "concat", "-safe", "0", "-i", listing, "-i", chapters,
            "-map", "0:a", "-map_metadata", "1", "-map_chapters", "1",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-f", "mp4", target,
        )  # fmt: skip
    finally:
        listing.unlink(missing_ok=True)
        chapters.unlink(missing_ok=True)
