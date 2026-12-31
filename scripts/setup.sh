#!/usr/bin/env bash
# Cài đặt trên macOS hoặc Linux: ./scripts/setup.sh [mlx|voxcpm|chatterbox]
set -euo pipefail
cd "$(dirname "$0")/.."

engine="${1:-}"
if [[ -z "$engine" ]]; then
  if [[ "$(uname -s)-$(uname -m)" == "Darwin-arm64" ]]; then
    engine=mlx
  elif command -v nvidia-smi >/dev/null; then
    engine=voxcpm
  else
    engine=chatterbox
  fi
fi
case "$engine" in
  mlx | voxcpm | chatterbox) ;;
  *) echo "✗ Không có engine '$engine'. Chọn: mlx, voxcpm, chatterbox" >&2; exit 1 ;;
esac

if ! command -v uv >/dev/null; then
  echo "✗ Chưa có uv. Cài theo https://docs.astral.sh/uv/getting-started/installation/ rồi chạy lại." >&2
  exit 1
fi
if ! command -v ffmpeg >/dev/null; then
  echo "✗ Chưa có ffmpeg. macOS: brew install ffmpeg | Ubuntu: sudo apt install ffmpeg" >&2
  exit 1
fi

echo "→ Engine: $engine"
[[ "$engine" == chatterbox ]] && echo "  Lưu ý: chatterbox chỉ đọc tiếng Anh."
[[ -f .env ]] || cp .env.example .env

echo "→ Cài thư viện"
uv sync --locked --extra "$engine"
echo "→ Tải model (vài GB, bị ngắt thì chạy lại để tải tiếp)"
uv run --no-sync voice-studio models download --engine "$engine"
echo "→ Kiểm tra"
uv run --no-sync voice-studio doctor

echo
echo "Xong. Mỗi lần mở terminal mới, chạy: source .venv/bin/activate"
