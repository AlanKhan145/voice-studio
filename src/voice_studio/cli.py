"""Command line for voice-studio."""

from __future__ import annotations

import platform
import shutil
from pathlib import Path
from typing import Annotated

import psutil
import typer

from . import audio, course, engines, models, voices
from .asr import Listener
from .config import ROOT, StudioError, models_dir
from .narrator import Narrator

app = typer.Typer(
    no_args_is_help=True, add_completion=False, help="Tạo giọng, clone giọng, đọc khoá học."
)
models_app = typer.Typer(no_args_is_help=True, help="Tải và xem model.")
voices_app = typer.Typer(no_args_is_help=True, help="Quản lý giọng đã lưu.")
course_app = typer.Typer(no_args_is_help=True, help="Đọc cả khoá học.")
app.add_typer(models_app, name="models")
app.add_typer(voices_app, name="voices")
app.add_typer(course_app, name="course")

EngineOpt = Annotated[str | None, typer.Option("--engine", help="mlx | voxcpm | chatterbox")]
ModelOpt = Annotated[str | None, typer.Option("--model", help="Dùng một model cụ thể của engine")]
StyleOpt = Annotated[
    str | None,
    typer.Option(
        "--style", help="natural | calm | lively, hoặc mô tả tự do (không dùng với chatterbox)"
    ),
]
CheckOpt = Annotated[
    bool, typer.Option("--check/--no-check", help="Nghe lại bằng Whisper để kiểm tra")
]
ForceOpt = Annotated[bool, typer.Option("--force", help="Bỏ qua kiểm tra RAM")]


def main() -> None:
    try:
        app()
    except StudioError as error:
        typer.secho(f"✗ {error}", fg="red", err=True)
        raise SystemExit(1) from None


@app.command()
def doctor() -> None:
    """Kiểm tra máy đã đủ điều kiện chạy chưa."""
    installed = engines.installed()
    disk = next(p for p in (models_dir(), *models_dir().parents) if p.exists())
    typer.echo(
        f"Máy        {platform.system()} {platform.machine()}, Python {platform.python_version()}"
    )
    typer.echo(
        f"RAM        trống {psutil.virtual_memory().available / 1e9:.1f}"
        f"/{psutil.virtual_memory().total / 1e9:.0f}GB"
    )
    typer.echo(f"Ổ model    trống {shutil.disk_usage(disk).free / 1e9:.0f}GB tại {models_dir()}")
    typer.echo(f"ffmpeg     {'có' if shutil.which('ffmpeg') else 'CHƯA CÓ'}")
    typer.echo(f"Engine     {', '.join(installed) or 'CHƯA CÀI, chạy scripts/setup.sh'}")
    needed = models.for_engine(installed[0]) if installed else []
    for model in needed:
        typer.echo(f"Model      {model.key}: {'có' if model.is_ready() else 'CHƯA TẢI'}")
    if not (installed and shutil.which("ffmpeg") and all(m.is_ready() for m in needed)):
        raise typer.Exit(1)


# ---------------------------------------------------------------- models


@models_app.command("list")
def models_list() -> None:
    """Các model repo này biết, và model nào đã tải."""
    for m in models.registry().values():
        mark = "✓" if m.is_ready() else " "
        typer.echo(f"{mark} {m.key:18} {m.engine:11} {m.size_gb:4.1f}GB  {m.license:11} {m.note}")


@models_app.command("download")
def models_download(
    keys: Annotated[
        list[str] | None, typer.Argument(help="Tên model. Bỏ trống: đủ cho engine đã cài")
    ] = None,
    engine: EngineOpt = None,
) -> None:
    """Tải model từ Hugging Face, đúng phiên bản đã ghim. Bị ngắt thì chạy lại để tải tiếp."""
    if keys:
        wanted = [models.get(key) for key in keys]
    else:
        name = engine or next(iter(engines.installed()), None)
        if name is None:
            raise StudioError("Chưa cài engine nào, hãy chỉ rõ --engine")
        wanted = models.for_engine(name)
    for model in wanted:
        models.download(model, typer.echo)


# ---------------------------------------------------------------- voices


@voices_app.command("list")
def voices_list() -> None:
    """Các giọng đã lưu."""
    for v in voices.list_all():
        typer.echo(f"{v.name:20} {v.lang}  {v.transcript[:70]}")


@voices_app.command("add")
def voices_add(
    name: Annotated[str, typer.Argument(help="Ví dụ: giang-vien")],
    source: Annotated[Path, typer.Argument(help="File audio hoặc video có giọng nói")],
    consent: Annotated[
        str,
        typer.Option(
            help='Ai cho phép dùng giọng này. Ví dụ: "Giọng của tôi"',
            prompt="Ai đã cho phép dùng giọng này",
        ),
    ],
    start: Annotated[float, typer.Option(help="Giây bắt đầu")] = 0.0,
    end: Annotated[float | None, typer.Option(help="Giây kết thúc")] = None,
    transcript: Annotated[
        str | None, typer.Option(help="Lời trong đoạn mẫu. Bỏ trống: tự nghe")
    ] = None,
    lang: Annotated[str | None, typer.Option(help="vi, en… Bỏ trống: tự nhận")] = None,
    denoise: Annotated[bool, typer.Option(help="Giảm nhẹ tiếng ồn nền")] = False,
) -> None:
    """Lưu một giọng để clone, từ file audio hoặc video."""
    if not consent.strip():
        raise StudioError("Cần ghi rõ ai đã cho phép dùng giọng này")
    folder = voices.voices_dir() / voices.check_name(name)
    if (folder / "voice.toml").exists():
        raise StudioError(f"Đã có giọng {name!r}. Xoá thư mục {folder} trước nếu muốn làm lại")
    if not source.is_file():
        raise StudioError(f"Không tìm thấy file {source}")
    folder.mkdir(parents=True, exist_ok=True)
    sample = folder / "ref.wav"
    seconds = audio.make_reference(source, sample, start, end, denoise)
    if seconds < 3:
        shutil.rmtree(folder)
        raise StudioError(f"Đoạn mẫu chỉ dài {seconds:.1f}s, cần ít nhất 3s (tốt nhất 6–20s)")
    if not 6 <= seconds <= 20:
        typer.secho(
            f"! Đoạn mẫu dài {seconds:.1f}s. Tốt nhất là 6–20s, dùng --start/--end", fg="yellow"
        )
    if transcript is None or lang is None:
        heard, detected = Listener().transcribe(sample, lang)
        transcript, lang = transcript or heard, lang or detected
        typer.echo(f"Nghe được ({lang}): {transcript}")
        typer.echo(f"Nếu sai, sửa trong {folder / 'voice.toml'}: lời khớp thì giọng mới giống")
    voices.Voice(name, lang, transcript, consent.strip()).save()
    typer.secho(f"✓ Đã lưu giọng {name}", fg="green")


@voices_app.command("design")
def voices_design(
    name: Annotated[str, typer.Argument(help="Ví dụ: co-giao")],
    describe: Annotated[str, typer.Option(help='"giọng nữ trẻ, ấm áp, nói chậm rãi"')],
    text: Annotated[str, typer.Option(help="Câu nói mẫu, nên dài 2–3 câu")],
    lang: Annotated[str, typer.Option()] = "vi",
    seed: Annotated[int, typer.Option(help="Đổi số này để ra giọng khác")] = 1,
    engine: EngineOpt = None,
    model: ModelOpt = None,
    force: ForceOpt = False,
) -> None:
    """Tạo một giọng mới từ mô tả, không cần mẫu của người thật."""
    folder = voices.voices_dir() / voices.check_name(name)
    if (folder / "voice.toml").exists():
        raise StudioError(f"Đã có giọng {name!r}")
    chosen = engines.create(engine, model)
    if chosen.name == "chatterbox":
        raise StudioError("Chatterbox không tạo được giọng từ mô tả. Cần engine mlx hoặc voxcpm")
    narrator = Narrator(chosen, lang, ROOT / "output/.cache", style=describe, force=force)
    [take] = narrator.takes([narrator.spoken(text)], seed)
    folder.mkdir(parents=True, exist_ok=True)
    audio.make_reference(take.path, folder / "ref.wav", 0, None, denoise=False)
    voices.Voice(name, lang, text, f"Giọng do máy tạo từ mô tả: {describe}").save()
    typer.secho(f"✓ Đã tạo giọng {name}. Nghe thử: {folder / 'ref.wav'}", fg="green")


# ---------------------------------------------------------------- say


@app.command()
def say(
    text: Annotated[str | None, typer.Argument(help="Nội dung cần đọc")] = None,
    file: Annotated[
        Path | None, typer.Option("--file", "-f", help="Đọc nội dung từ file .txt/.md")
    ] = None,
    voice: Annotated[str | None, typer.Option("--voice", "-v", help="Tên giọng đã lưu")] = None,
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("output/say.wav"),
    lang: Annotated[str | None, typer.Option(help="Mặc định theo giọng")] = None,
    style: StyleOpt = None,
    takes: Annotated[int, typer.Option(min=1, max=10, help="Số bản đọc khác nhau để bạn chọn")] = 1,
    engine: EngineOpt = None,
    model: ModelOpt = None,
    check: CheckOpt = True,
    force: ForceOpt = False,
) -> None:
    """Đọc một đoạn ngắn. Nội dung dài nên dùng `course`."""
    if (text is None) == (file is None):
        raise StudioError("Cần nội dung hoặc --file (chỉ một trong hai)")
    if out.suffix.lower() not in (".wav", ".mp3"):
        raise StudioError("File xuất ra phải là .wav hoặc .mp3")
    chosen_voice = voices.load(voice) if voice else None
    narrator = Narrator(
        engines.create(engine, model),
        lang or (chosen_voice.lang if chosen_voice else "vi"),
        ROOT / "output/.cache",
        voice=chosen_voice,
        style=style or "natural",
        listener=Listener() if check else None,
        force=force,
    )
    source = text if text is not None else file.read_text(encoding="utf-8")
    for index, path, error in course.say(narrator, source, out, takes):
        note = f" (lệch {error:.0%}, nên nghe lại)" if error > narrator.max_error else ""
        typer.echo(f"✓ {index}/{takes} {path}{note}")


# ---------------------------------------------------------------- course


@course_app.command("new")
def course_new(
    folder: Path,
    voice: Annotated[str, typer.Option("--voice", "-v")] = "giang-vien",
    lang: Annotated[str, typer.Option()] = "vi",
) -> None:
    """Tạo thư mục khoá học mẫu."""
    if (folder / "course.toml").exists():
        raise StudioError(f"{folder} đã có khoá học")
    (folder / "lessons").mkdir(parents=True, exist_ok=True)
    (folder / "course.toml").write_text(
        f'title = "Tên khoá học"\nauthor = ""\nlang = "{lang}"\nvoice = "{voice}"\n'
        'style = "natural"\n\n'
        '# Cách đọc tên riêng và từ viết tắt\n[pronunciation]\n# "AI" = "ây ai"\n',
        encoding="utf-8",
    )
    (folder / "lessons/01-gioi-thieu.md").write_text(
        "# Bài 1: Giới thiệu\n\nNội dung bài học ở đây.\n", encoding="utf-8"
    )
    typer.echo(f"✓ Đã tạo {folder}. Thêm bài vào {folder / 'lessons'} rồi chạy:")
    typer.echo(f"  voice-studio course build {folder}")


@course_app.command("check")
def course_check(folder: Path) -> None:
    """Xem trước sẽ đọc gì và dài bao lâu, không cần model."""
    data = course.Course.load(folder)
    total = 0
    for lesson in data.lessons():
        size = sum(len(c.text) for c in lesson.chunks(300))
        total += size
        minutes = size / course.CHARS_PER_SECOND / 60
        typer.echo(f"{lesson.slug:32} ~{minutes:5.1f} phút  {lesson.title}")
    minutes = total / course.CHARS_PER_SECOND / 60
    typer.echo(f"Tổng ~{minutes:.0f} phút, giọng {data.voice}, ngôn ngữ {data.lang}")


@course_app.command("build")
def course_build(
    folder: Path,
    only: Annotated[str | None, typer.Option(help="Chỉ làm bài có tên chứa chuỗi này")] = None,
    voice: Annotated[
        str | None, typer.Option("--voice", "-v", help="Thay giọng trong course.toml")
    ] = None,
    style: StyleOpt = None,
    engine: EngineOpt = None,
    model: ModelOpt = None,
    check: CheckOpt = True,
    tries: Annotated[
        int, typer.Option(min=1, max=10, help="Số lần đọc lại tối đa khi sai lời")
    ] = 3,
    force: ForceOpt = False,
) -> None:
    """Đọc cả khoá học ra MP3, phụ đề và M4B. Bị ngắt thì chạy lại để làm tiếp."""
    data = course.Course.load(folder)
    narrator = Narrator(
        engines.create(engine, model),
        data.lang,
        data.build / "takes",
        voice=voices.load(voice or data.voice),
        style=style or data.style,
        listener=Listener() if check else None,
        pronunciation=data.pronunciation,
        tries=tries,
        force=force,
    )
    result = course.build(data, narrator, only, typer.echo)
    typer.secho(f"✓ {result.seconds / 60:.1f} phút audio trong {data.output}", fg="green")
    serious = sum(p.serious for p in result.problems)
    if serious:
        typer.secho(f"! {serious} đoạn nên nghe lại, xem {data.output / 'report.md'}", fg="yellow")
    elif result.problems:
        typer.echo(f"  {len(result.problems)} đoạn lệch nhẹ, xem {data.output / 'report.md'}")


if __name__ == "__main__":
    main()
