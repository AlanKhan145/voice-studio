# /// script
# requires-python = ">=3.11"
# dependencies = ["huggingface-hub>=1.0"]
# ///
"""Tải model từ Hugging Face mà không cần cài cả dự án.

uv run scripts/download_models.py --engine mlx          # đủ model cho Mac Apple Silicon
uv run scripts/download_models.py --engine voxcpm       # cho máy có GPU NVIDIA
uv run scripts/download_models.py --engine chatterbox   # tiếng Anh, chạy CPU
uv run scripts/download_models.py whisper-small         # một model cụ thể
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voice_studio import models  # noqa: E402
from voice_studio.config import StudioError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("keys", nargs="*", help="tên model trong src/voice_studio/models.toml")
    parser.add_argument("--engine", choices=["chatterbox", "mlx", "voxcpm"])
    args = parser.parse_args()
    if not args.keys and not args.engine:
        parser.error("cần tên model hoặc --engine")
    try:
        wanted = [models.get(key) for key in args.keys]
        if args.engine:
            wanted += models.for_engine(args.engine)
        for model in wanted:
            models.download(model)
    except StudioError as error:
        print(f"✗ {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
