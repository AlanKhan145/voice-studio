# voice-studio

Tạo giọng nói, clone giọng và đọc cả khoá học thành audio, chạy hoàn toàn trên máy của bạn bằng model mở từ Hugging Face.

- **Đọc văn bản** tiếng Việt, tiếng Anh và 28 ngôn ngữ khác.
- **Clone giọng** từ một đoạn audio hoặc video dài 6–20 giây.
- **Tạo giọng mới** từ mô tả, không cần mẫu của người thật.
- **Đọc cả khoá học**: thư mục bài viết Markdown thành MP3 từng bài, phụ đề SRT và một file M4B có mục lục chương.
- **Tự kiểm tra lời đọc**: Whisper nghe lại từng đoạn, đoạn nào sai thì đọc lại, vẫn sai thì ghi vào báo cáo.
- **Làm tiếp được**: bị ngắt giữa chừng hoặc sửa một câu thì chỉ đọc lại phần còn thiếu.

## Cài đặt

Cần [uv](https://docs.astral.sh/uv/getting-started/installation/) và [ffmpeg](https://ffmpeg.org/download.html). Script tự chọn engine hợp với máy, cài thư viện và tải model.

```bash
git clone https://github.com/AlanKhan145/voice-studio.git
cd voice-studio
./scripts/setup.sh              # Windows: .\scripts\setup.ps1
source .venv/bin/activate       # Windows: .venv\Scripts\Activate.ps1
```

| Engine | Máy phù hợp | Ngôn ngữ | Model tải về | Bộ nhớ |
|---|---|---|---|---|
| `mlx` | Mac Apple Silicon | 30, có tiếng Việt | VoxCPM2 8-bit, 3,2GB | ~5GB RAM trống |
| `voxcpm` | GPU NVIDIA | 30, có tiếng Việt | VoxCPM2, 5GB | ~8GB VRAM |
| `chatterbox` | Máy bất kỳ, chạy bằng CPU | Chỉ tiếng Anh | Chatterbox, 3,2GB | ~5GB RAM trống |

Mỗi engine tải thêm Whisper (1,6GB) để kiểm tra lời đọc. Muốn chọn engine khác: `./scripts/setup.sh chatterbox`. Mỗi lúc chỉ cài một engine, vì chúng cần các phiên bản thư viện khác nhau.

## Dùng nhanh

### Lưu một giọng

```bash
# Clone từ audio hoặc video
voice-studio voices add giang-vien bai-giang.mp4 --start 12 --end 27 --consent "Giọng của tôi"

# Hoặc tạo giọng mới từ mô tả (engine mlx, voxcpm)
voice-studio voices design co-giao \
  --describe "giọng nữ miền Bắc, trẻ, ấm áp, nói rõ ràng" \
  --text "Chào các bạn, mình rất vui được gặp các bạn hôm nay. Chúng ta cùng bắt đầu bài học nhé."
```

Mẫu tốt: một người nói, không nhạc nền, ít vang, dài 6–20 giây. Giọng clone sẽ bắt chước cả nhịp nói lẫn cảm xúc trong mẫu, nên hãy chọn đoạn nói đúng kiểu bạn cần.

### Đọc một đoạn ngắn

```bash
voice-studio say "Xin chào các bạn!" --voice giang-vien --out output/chao.mp3
voice-studio say --file kich-ban.txt --voice giang-vien --takes 4   # 4 bản khác nhau để chọn
voice-studio say "Hello everyone!" --voice giang-vien --lang en --style lively
```

### Đọc cả khoá học

```bash
voice-studio course new khoa-hoc/doc-sach --voice giang-vien
# Bỏ các bài .md vào khoa-hoc/doc-sach/lessons, rồi:
voice-studio course check khoa-hoc/doc-sach     # xem trước thời lượng, không cần model
voice-studio course build khoa-hoc/doc-sach     # kết quả nằm trong output/
```

Có sẵn khoá mẫu ở [examples/khoa-hoc-mau](examples/khoa-hoc-mau). Cách viết bài, chèn quãng nghỉ và sửa phát âm: [docs/khoa-hoc.md](docs/khoa-hoc.md).

## Chuyển sang máy khác

Clone repo rồi chạy lại script cài đặt. Phiên bản thư viện được khoá trong `uv.lock`, phiên bản model được ghim bằng mã commit trong [models.toml](src/voice_studio/models.toml), nên máy nào cũng nhận đúng một bản.

```bash
uv run scripts/download_models.py --engine mlx   # chỉ tải model, chưa cần cài dự án
voice-studio models list                         # model nào đã có
voice-studio doctor                              # máy còn thiếu gì
```

Tải bị ngắt thì chạy lại, script sẽ tải tiếp. Hai thư mục **không** nằm trên git: `models/` (tải lại được) và `voices/` (giọng nói là dữ liệu cá nhân, bạn tự chép sang). Muốn để model ở ổ khác, đặt `VOICE_STUDIO_MODELS` trong `.env`.

## Dùng giọng người khác

Chỉ clone giọng khi người đó đã đồng ý. `voices add` yêu cầu ghi lại ai đã cho phép, và lưu cùng giọng. Khi đăng nội dung, hãy cho người nghe biết đây là giọng do AI tạo.

## Phát triển

```bash
uv sync                 # môi trường không có engine, đủ để chạy test
uv run pytest
uv run ruff check . && uv run ruff format .
```

Cách các phần ghép với nhau và lý do chọn: [docs/kien-truc.md](docs/kien-truc.md).

## Giấy phép

Mã nguồn: [MIT](LICENSE). Model có giấy phép riêng: VoxCPM2 (Apache-2.0), Chatterbox (MIT), Whisper (MIT).
