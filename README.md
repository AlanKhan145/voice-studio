# voice-studio

[![CI](https://github.com/AlanKhan145/voice-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/AlanKhan145/voice-studio/actions/workflows/ci.yml)

Tạo giọng nói, nhái giọng và đọc cả khoá học thành audio. Mọi thứ chạy trên máy của bạn bằng model mở từ Hugging Face: không cần trả phí theo số chữ, không gửi giọng nói đi đâu.

- [Tính năng](#tính-năng)
- [Yêu cầu máy](#yêu-cầu-máy)
- [Cài đặt](#cài-đặt)
- [Bắt đầu nhanh](#bắt-đầu-nhanh)
- [Giọng nói](#giọng-nói)
- [Đọc một đoạn ngắn](#đọc-một-đoạn-ngắn)
- [Đọc cả khoá học](#đọc-cả-khoá-học)
- [Model](#model)
- [Chuyển sang máy khác](#chuyển-sang-máy-khác)
- [Cấu hình](#cấu-hình)
- [Tất cả các lệnh](#tất-cả-các-lệnh)
- [Xử lý lỗi thường gặp](#xử-lý-lỗi-thường-gặp)
- [Giới hạn hiện tại](#giới-hạn-hiện-tại)
- [Phát triển](#phát-triển)
- [Dùng giọng có trách nhiệm](#dùng-giọng-có-trách-nhiệm)
- [Giấy phép](#giấy-phép)

## Tính năng

- **Đọc văn bản** bằng 30 ngôn ngữ, có tiếng Việt và tiếng Anh.
- **Nhái giọng** từ một đoạn audio hoặc video dài 6–20 giây.
- **Tạo giọng mới** từ một câu mô tả, không cần mẫu của người thật.
- **Đọc cả khoá học:** một thư mục bài viết Markdown thành MP3 từng bài, phụ đề SRT và một file M4B có mục lục chương.
- **Tự kiểm tra lời đọc:** Whisper nghe lại từng đoạn. Đoạn sai được đọc lại, tổng cộng tối đa 3 lượt, và mọi chỗ còn lệch đều nằm trong báo cáo.
- **Làm tiếp được:** bị ngắt giữa chừng, hoặc sửa một câu, thì chỉ đọc lại phần còn thiếu.
- **Cài lại y hệt trên máy khác:** phiên bản thư viện và model đều được ghim.

## Yêu cầu máy

Repo có ba engine đọc. Script cài đặt tự chọn engine hợp với máy.

| Engine | Máy phù hợp | Ngôn ngữ | Bộ nhớ cần trống | Dung lượng tải |
|---|---|---|---|---|
| `mlx` | Mac Apple Silicon (M1 trở lên) | 30, có tiếng Việt | ~5GB RAM | ~5GB |
| `voxcpm` | GPU NVIDIA | 30, có tiếng Việt | ~8GB VRAM | ~7GB |
| `chatterbox` | Máy bất kỳ, chạy bằng CPU | **Chỉ tiếng Anh** | ~5GB RAM | ~5GB |

Dung lượng trên gồm model đọc và Whisper, chưa tính thư viện. Mỗi môi trường chỉ cài một engine, vì các engine cần phiên bản thư viện khác nhau.

Cần cài trước: [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/getting-started/installation/) và [ffmpeg](https://ffmpeg.org/download.html). Không cần cài Python, `uv` tự lo.

## Cài đặt

### macOS

```bash
brew install git uv ffmpeg
git clone https://github.com/AlanKhan145/voice-studio.git
cd voice-studio
./scripts/setup.sh
source .venv/bin/activate
```

### Ubuntu

```bash
sudo apt install git ffmpeg
curl -LsSf https://astral.sh/uv/install.sh | sh      # rồi mở lại terminal
git clone https://github.com/AlanKhan145/voice-studio.git
cd voice-studio
./scripts/setup.sh
source .venv/bin/activate
```

### Windows (PowerShell)

```powershell
winget install Git.Git astral-sh.uv Gyan.FFmpeg      # rồi mở lại PowerShell
git clone https://github.com/AlanKhan145/voice-studio.git
cd voice-studio
Set-ExecutionPolicy -Scope Process Bypass            # cho phép chạy script trong cửa sổ này
.\scripts\setup.ps1
.venv\Scripts\Activate.ps1
```

Repo đang để riêng tư, nên máy mới cần đăng nhập GitHub trước khi clone: cài [GitHub CLI](https://cli.github.com) rồi chạy `gh auth login`.

Script làm ba việc: cài thư viện, tải model và kiểm tra máy. Tải bị ngắt thì chạy lại, nó sẽ tải tiếp. Muốn tự chọn engine, thêm tên vào sau: `./scripts/setup.sh chatterbox`.

Mỗi lần mở terminal mới, kích hoạt lại môi trường bằng dòng cuối ở trên. Kiểm tra máy bất cứ lúc nào bằng `voice-studio doctor`.

## Bắt đầu nhanh

Với engine `mlx` hoặc `voxcpm`:

```bash
# 1. Tạo một giọng
voice-studio voices design co-giao \
  --describe "giọng nữ miền Bắc, trẻ, ấm áp, nói rõ ràng" \
  --text "Chào các bạn, mình rất vui được gặp các bạn hôm nay. Chúng ta cùng bắt đầu bài học nhé."

# 2. Đọc thử một câu
voice-studio say "Xin chào các bạn!" --voice co-giao --out output/chao.mp3

# 3. Đọc khoá học mẫu
voice-studio course build examples/khoa-hoc-mau
```

Với engine `chatterbox` (tiếng Anh), không cần tạo giọng trước:

```bash
voice-studio say "Hello everyone! Let's get started." --lang en --out output/hello.mp3
```

## Giọng nói

### Nhái giọng từ audio hoặc video

```bash
voice-studio voices add giang-vien bai-giang.mp4 --start 12 --end 27 --consent "Giọng của tôi"
```

Lệnh này cắt đoạn từ giây 12 đến 27, chỉnh âm lượng, nghe để ghi lại lời trong mẫu, rồi lưu vào `voices/giang-vien/`.

**Xem lại lời mà máy nghe được.** Nếu sai, hãy sửa dòng `transcript` trong `voices/giang-vien/voice.toml`. Engine `mlx` và `voxcpm` dựa vào lời này để bắt chước cách nói, nên lời khớp thì giọng mới giống. Tên riêng rất hay bị nghe nhầm.

Chọn mẫu tốt là yếu tố quan trọng nhất:

| Nên | Tránh |
|---|---|
| Một người nói, 6–20 giây liền mạch | Nhiều người, hoặc cắt giữa câu |
| Phòng yên, micro gần | Nhạc nền, tiếng vang, gió |
| Đúng cảm xúc và tốc độ bạn muốn | Đọc đều đều nếu bạn cần giọng sôi nổi |

Giọng nhái bắt chước cả nhịp nói lẫn tiếng ồn trong mẫu. Có chút tiếng ồn nền thì thêm `--denoise`.

### Tạo giọng mới từ mô tả

```bash
voice-studio voices design nam-tram \
  --describe "giọng nam trung niên, trầm, điềm tĩnh, nói chậm" \
  --text "Xin chào các bạn. Hôm nay chúng ta sẽ cùng tìm hiểu một chủ đề rất thú vị." \
  --seed 2
```

Không thích thì đổi `--seed` để ra giọng khác. Giọng tạo ra được lưu thành mẫu, nên các bài sau luôn dùng đúng một giọng. Engine `chatterbox` không có tính năng này.

### Xem và xoá

```bash
voice-studio voices list
rm -r voices/nam-tram        # xoá một giọng, cũng là cách để làm lại từ đầu
```

## Đọc một đoạn ngắn

```bash
voice-studio say "Xin chào các bạn!" --voice co-giao --out output/chao.mp3
voice-studio say --file kich-ban.txt --voice co-giao           # ra output/say.wav
voice-studio say "Hello!" --voice co-giao --lang en            # giọng Việt nói tiếng Anh
```

**Cần ngữ điệu hay nhất?** Mỗi lần đọc có ngữ điệu hơi khác nhau. Hãy xuất nhiều bản rồi chọn bằng tai:

```bash
voice-studio say --file quang-cao.txt --voice co-giao --takes 4 --out output/qc.mp3
# ra qc-1.mp3, qc-2.mp3, qc-3.mp3, qc-4.mp3
```

**Đổi kiểu đọc** bằng `--style`:

| Kiểu | Kết quả |
|---|---|
| `natural` (mặc định) | Bám sát cách nói trong mẫu nhất |
| `calm` | Điềm tĩnh, chậm rãi |
| `lively` | Vui, nhiều năng lượng |
| Mô tả tự do, ví dụ `"thì thầm, bí ẩn"` | Theo mô tả (chỉ `mlx` và `voxcpm`) |

Đổi kiểu đọc có thể làm giọng bớt giống mẫu.

## Đọc cả khoá học

### 1. Tạo khoá học

```bash
voice-studio course new khoa-hoc/doc-sach --voice co-giao
```

```
khoa-hoc/doc-sach/
├── course.toml              # tên khoá, giọng, cách đọc tên riêng
└── lessons/
    └── 01-gioi-thieu.md     # bài mẫu, thêm 02-….md, 03-….md cho các bài sau
```

### 2. Sửa `course.toml`

```toml
title = "Đọc sách hiệu quả"
author = "Tên giảng viên"
lang = "vi"
voice = "co-giao"
style = "natural"

[pronunciation]
"PDF" = "pê đê ép"
"Otia" = "ô ti a"
```

### 3. Viết bài

```markdown
# Bài 1: Vì sao ta khó tập trung?

Một thông báo mới chỉ mất 3 giây để xem, còn một chương sách cần tới 30 phút.

<!-- pause 1.5 -->

- Tắt thông báo trước khi đọc.
- Đọc từng đoạn ngắn.

<!-- skip -->
Ghi chú riêng, không được đọc lên.
<!-- /skip -->
```

Máy đọc tiêu đề, đoạn văn và danh sách, nghỉ dài ngắn theo từng loại. Code, bảng và hình được bỏ qua. Số như `92%`, `1.250` hay `8:30` được tự viết thành chữ. Toàn bộ quy tắc nằm trong [docs/khoa-hoc.md](docs/khoa-hoc.md).

### 4. Đọc

```bash
voice-studio course check khoa-hoc/doc-sach             # xem số bài và thời lượng, không cần model
voice-studio course build khoa-hoc/doc-sach --only 01   # nghe thử bài 1 trước
voice-studio course build khoa-hoc/doc-sach             # đọc toàn bộ
```

Kết quả nằm trong `khoa-hoc/doc-sach/output/`:

| File | Dùng để |
|---|---|
| `01-gioi-thieu.mp3` | Audio từng bài |
| `01-gioi-thieu.srt` | Phụ đề, ghép được vào video |
| `doc-sach.m4b` | Cả khoá trong một file, có mục lục chương (chỉ có khi đọc toàn bộ) |
| `report.md` | Danh sách đoạn nên nghe lại |

Dừng bằng `Ctrl + C` lúc nào cũng được, chạy lại sẽ làm tiếp. Sửa vài câu rồi build lại thì chỉ các đoạn đó được đọc lại.

Trên Mac M4 16GB, khoá mẫu dài 39 giây mất 107 giây, tính cả nạp model và nghe lại. Khoá dài và máy khác có thể chênh nhiều, nên hãy đo bằng bài đầu tiên. Thêm `--no-check` để bỏ bước nghe lại và chạy nhanh hơn.

## Model

| Model | Engine | Tải về | Giấy phép | Ghi chú |
|---|---|---|---|---|
| [`voxcpm2-mlx-8bit`](https://huggingface.co/mlx-community/VoxCPM2-8bit) | `mlx` | 3,2GB | Apache-2.0 | Mặc định trên Mac |
| [`voxcpm2-mlx-4bit`](https://huggingface.co/mlx-community/VoxCPM2-4bit) | `mlx` | 2,3GB | Apache-2.0 | Tuỳ chọn, nhẹ hơn |
| [`voxcpm2`](https://huggingface.co/openbmb/VoxCPM2) | `voxcpm` | 5GB | Apache-2.0 | Cho GPU NVIDIA |
| [`chatterbox`](https://huggingface.co/ResembleAI/chatterbox) | `chatterbox` | 3,2GB | MIT | Tiếng Anh |
| [`whisper-turbo`](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo) | nghe lại | 1,6GB | MIT | Mặc định |
| [`whisper-small`](https://huggingface.co/Systran/faster-whisper-small) | nghe lại | 0,5GB | MIT | Tuỳ chọn, hay nghe nhầm tiếng Việt |

```bash
voice-studio models list                        # model nào đã có
voice-studio models download                    # tải đủ cho engine đang cài
voice-studio models download voxcpm2-mlx-4bit   # tải một model cụ thể
voice-studio say "Xin chào" --voice co-giao --model voxcpm2-mlx-4bit
```

Chỉ muốn tải model mà chưa cài dự án, ví dụ để chép sang máy không có mạng:

```bash
uv run scripts/download_models.py --engine mlx
```

Model nằm trong `models/`. Mỗi model được ghim theo mã commit trong [models.toml](src/voice_studio/models.toml), nên hai máy tải cách nhau một năm vẫn giống nhau. Muốn nâng cấp, đổi `revision` trong file đó rồi tải lại.

## Chuyển sang máy khác

1. Trên máy mới, làm theo phần [Cài đặt](#cài-đặt). Script tự tải lại model.
2. Chép thư mục `voices/` từ máy cũ sang nếu muốn dùng lại các giọng đã lưu.
3. Chạy `voice-studio doctor` để chắc là không thiếu gì.

| Thư mục | Có trên git? | Vì sao |
|---|---|---|
| `models/` | Không | Nặng, script tải lại được |
| `voices/` | Không | Giọng nói là dữ liệu cá nhân |
| `output/`, `build/` | Không | Sinh ra khi chạy |
| `.env` | Không | Có thể chứa token |

Khoá học của bạn đặt trong repo thì phần bài viết vẫn lên git bình thường, chỉ audio là không.

## Cấu hình

Không bắt buộc. Script cài đặt tạo sẵn file `.env` từ [.env.example](.env.example), bỏ dấu `#` ở dòng cần dùng.

| Biến | Tác dụng | Mặc định |
|---|---|---|
| `VOICE_STUDIO_MODELS` | Thư mục chứa model, đặt sang ổ khác khi ổ chính sắp đầy | `./models` |
| `VOICE_STUDIO_VOICES` | Thư mục chứa giọng | `./voices` |
| `VOICE_STUDIO_ENGINE` | `mlx`, `voxcpm` hoặc `chatterbox` | Engine đã cài |
| `VOICE_STUDIO_DEVICE` | `cpu`, `cuda` hoặc `mps`, cho `voxcpm` và `chatterbox` | Tự chọn |
| `VOICE_STUDIO_ASR_DEVICE` | Nơi chạy Whisper: `cpu` hoặc `cuda` | `cpu` |
| `HF_TOKEN` | [Token Hugging Face](https://huggingface.co/settings/tokens), giúp tải nhanh hơn | Không có |

## Tất cả các lệnh

Thêm `--help` sau bất kỳ lệnh nào để xem đầy đủ.

| Lệnh | Việc |
|---|---|
| `voice-studio doctor` | Kiểm tra máy còn thiếu gì |
| `voice-studio models list` | Xem các model |
| `voice-studio models download [TÊN…]` | Tải model |
| `voice-studio voices list` | Xem các giọng đã lưu |
| `voice-studio voices add TÊN FILE --consent "…"` | Nhái giọng từ audio hoặc video |
| `voice-studio voices design TÊN --describe "…" --text "…"` | Tạo giọng từ mô tả |
| `voice-studio say "…"` | Đọc một đoạn ngắn |
| `voice-studio course new THƯ_MỤC` | Tạo khoá học mới |
| `voice-studio course check THƯ_MỤC` | Xem trước khoá học |
| `voice-studio course build THƯ_MỤC` | Đọc khoá học |

Tuỳ chọn hay dùng:

| Tuỳ chọn | Dùng với | Tác dụng |
|---|---|---|
| `--voice`, `-v` | `say`, `course new`, `course build` | Chọn giọng |
| `--out`, `-o` | `say` | File kết quả, `.wav` hoặc `.mp3` |
| `--file`, `-f` | `say` | Đọc nội dung từ file |
| `--takes N` | `say` | Xuất N bản đọc để chọn |
| `--lang` | `say`, `voices add`, `voices design`, `course new` | Mã ngôn ngữ, ví dụ `vi`, `en` |
| `--style` | `say`, `course build` | Kiểu đọc |
| `--start`, `--end` | `voices add` | Cắt đoạn mẫu, tính bằng giây |
| `--transcript` | `voices add` | Tự ghi lời trong mẫu, khỏi cần máy nghe |
| `--only CHUỖI` | `course build` | Chỉ làm bài có tên chứa chuỗi này |
| `--tries N` | `course build` | Số lượt đọc tối đa cho mỗi đoạn, mặc định 3 |
| `--no-check` | `say`, `course build` | Bỏ bước nghe lại |
| `--force` | `say`, `voices design`, `course build` | Bỏ qua kiểm tra RAM |

Mã ngôn ngữ của `mlx` và `voxcpm`: `ar da de el en es fi fr he hi id it ja km ko lo ms my nl no pl pt ru sv sw th tl tr vi zh`. Việc tự viết số thành chữ chỉ có ở tiếng Việt và tiếng Anh.

## Xử lý lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `command not found: voice-studio` | Chưa kích hoạt môi trường: `source .venv/bin/activate` |
| `… cần khoảng 5GB RAM, máy đang trống …` | Đóng ứng dụng nặng như Blender hay trình duyệt nhiều tab. Vẫn thiếu thì dùng `voxcpm2-mlx-4bit`, hoặc `--force` nếu chấp nhận máy chạy chậm |
| `Chưa có model …` | `voice-studio models download` |
| Tải model đứng yên hoặc lỗi mạng | `Ctrl + C` rồi chạy lại, sẽ tải tiếp. Hay bị thì đặt `HF_TOKEN` |
| `Ổ chứa … chỉ còn …` | Đặt `VOICE_STUDIO_MODELS` trong `.env` sang ổ khác |
| `Engine chatterbox không đọc được ngôn ngữ 'vi'` | Chatterbox chỉ biết tiếng Anh. Tiếng Việt cần `mlx` hoặc `voxcpm` |
| Lần chạy đầu rất lâu, chưa thấy gì | Máy đang nạp thư viện, có thể mất vài phút nếu để repo trên ổ ngoài. Các lần sau nhanh hơn |
| Giọng nhái không giống | Kiểm tra `transcript` trong `voice.toml`, đổi đoạn mẫu sạch hơn, dùng `--style natural` |
| Giọng bị rè hoặc có tiếng ồn | Mẫu có tiếng ồn. Chọn đoạn khác hoặc thêm `--denoise` khi `voices add` |
| Đọc sai tên riêng, từ viết tắt | Thêm vào `[pronunciation]` trong `course.toml` |
| Thư viện bị lệch sau khi chạy `uv run` | Chạy lại `./scripts/setup.sh`. Hãy dùng môi trường đã kích hoạt thay vì `uv run` |

## Giới hạn hiện tại

- **Đã chạy thật trên Mac M4 16GB:** engine `mlx` (tạo giọng, nhái giọng, đọc khoá mẫu tiếng Việt) và `chatterbox` (tiếng Anh).
- **Chưa chạy thật:** engine `voxcpm` trên GPU NVIDIA, script cho Windows và model `voxcpm2-mlx-4bit`.
- Bước nghe lại bắt được lỗi sai, thiếu, thừa chữ, nhưng **không đánh giá được ngữ điệu**. Hãy nghe lại trước khi phát hành.
- Trong tiếng Việt, sai một dấu thường chưa tới ngưỡng đọc lại. Các chỗ này nằm ở mục "Lệch nhẹ" của `report.md`.
- Bài học phải là `.md` hoặc `.txt`. Word, PowerPoint và PDF cần chuyển sang trước.
- Repo chỉ tạo audio và phụ đề, không chỉnh khẩu hình trong video.

## Phát triển

```bash
uv sync                                   # môi trường không có engine, đủ để chạy test
uv run pytest
uv run ruff check . && uv run ruff format .
```

Nên làm việc này ở một bản clone riêng, để không làm lệch môi trường đang dùng để đọc. Test dùng engine giả nên không cần model hay GPU. GitHub Actions chạy cùng bộ kiểm tra trên Ubuntu và macOS mỗi khi đẩy code.

```
src/voice_studio/
├── cli.py          # các lệnh
├── models.toml     # danh mục model đã ghim phiên bản
├── models.py       # tải model
├── voices.py       # giọng đã lưu
├── text.py         # chia đoạn, viết số thành chữ, so lời
├── narrator.py     # đọc, nghe lại, đọc lại khi sai
├── course.py       # ghép bài, phụ đề, báo cáo
├── audio.py        # âm lượng, cắt im lặng, MP3 và M4B
├── asr.py          # nghe lại bằng Whisper
└── engines/        # mlx, voxcpm, chatterbox
```

Lý do của các quyết định chính và cách thêm một engine: [docs/kien-truc.md](docs/kien-truc.md).

## Dùng giọng có trách nhiệm

- Chỉ nhái giọng khi người đó đã đồng ý. `voices add` bắt buộc ghi ai đã cho phép và lưu cùng giọng.
- Không dùng giọng người khác để nói những điều họ không nói, nhất là lời khen sản phẩm.
- Khi đăng nội dung, hãy cho người nghe biết đây là giọng do AI tạo.

## Giấy phép

Mã nguồn theo giấy phép [MIT](LICENSE). Model có giấy phép riêng, xem bảng ở phần [Model](#model).
