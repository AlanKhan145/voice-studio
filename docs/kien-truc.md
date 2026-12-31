# Kiến trúc

```
Markdown ──► text.py ──► narrator.py ──► course.py ──► audio.py ──► MP3, SRT, M4B
             chia đoạn    │      ▲        ghép, nghỉ     ffmpeg
             viết số      ▼      │
                       engines/  asr.py
                       đọc       nghe lại
```

| File | Việc |
|---|---|
| `models.toml`, `models.py` | Danh mục model, tải và kiểm tra đủ file |
| `voices.py` | Giọng đã lưu: mẫu audio, lời của mẫu, ai cho phép dùng |
| `text.py` | Đọc Markdown, chia đoạn, viết số thành chữ, đếm từ sai |
| `engines/` | Mỗi engine một file, cùng một giao diện `load()` và `speak()` |
| `narrator.py` | Đọc, nghe lại, đọc lại khi sai, lưu từng đoạn |
| `course.py` | Ghép đoạn thành bài, ghép bài thành khoá, viết báo cáo |

## Các quyết định chính

**Ghim model bằng mã commit 40 ký tự.** Nhánh và tag trên Hugging Face có thể đổi nội dung. Mã commit thì không, nên hai máy tải cách nhau một năm vẫn giống nhau. Model chỉ được coi là sẵn sàng khi đủ mọi file với đúng kích thước.

**Mỗi môi trường một engine.** `chatterbox-tts` đòi `transformers==5.2.0`, còn `mlx-audio` đòi từ 5.14 trở lên. `pyproject.toml` khai báo các engine xung đột nhau để `uv` khoá riêng từng nhánh. Sau khi cài, hãy dùng `.venv` đã kích hoạt hoặc `uv run --no-sync`: lệnh `uv run` thường sẽ đồng bộ về nhánh không có engine và có thể đổi phiên bản thư viện.

**Chia đoạn theo câu, không cắt giữa câu.** Model đọc đoạn quá dài dễ bỏ chữ hoặc nói lan man, đoạn quá ngắn thì ngữ điệu rời rạc. Các câu trong cùng đoạn văn được gom tới giới hạn của engine (khoảng 280–300 ký tự), không gom qua ranh giới đoạn văn.

**Nghe lại từng đoạn.** Whisper chép lại lời, so với kịch bản theo tỉ lệ từ sai. Quá 12% thì đọc lại với seed khác, tối đa 3 lần, giữ lần tốt nhất và đưa vào `report.md`. Đoạn lệch ít hơn ngưỡng không đọc lại nhưng vẫn được liệt kê, vì trong tiếng Việt sai một dấu cũng đổi nghĩa. Hai bên đều được viết số thành chữ trước khi so, nên "92%" và "chín mươi hai phần trăm" là một. Đoạn đọc nhanh hoặc chậm bất thường cũng bị coi là lỗi.

**Lưu đoạn theo nội dung.** Tên file của mỗi đoạn là mã băm của engine, phiên bản model, giọng, kiểu đọc, lời và seed. Nhờ vậy không cần file trạng thái: chạy lại thì đoạn nào có rồi được dùng luôn, sửa một câu thì chỉ câu đó đổi mã.

**Âm lượng bằng một mức tăng cố định.** Các đoạn được cân về cùng mức (lệch tối đa 6 dB), rồi cả bài được chỉnh một lần về khoảng −19 LUFS (bộ giới hạn đỉnh có thể làm thấp hơn dưới 1 LU). Cách này không kéo tiếng nền lên ở chỗ im lặng như bộ nén tự động. Mẫu giọng được giữ ở −23 LUFS vì mẫu quá to làm giọng clone bị vỡ tiếng.

**Đọc hết một bài rồi mới nghe lại.** Khi RAM không dư, model đọc được nhả ra trước khi nạp Whisper. Đo trên M4 16GB, VoxCPM2 8-bit cần tối đa 4,5GB và Whisper turbo 2,2GB. MLX mặc định giữ lại bộ nhớ đã dùng, nên engine `mlx` giới hạn phần đệm này ở 256MB; không giới hạn thì model chiếm hơn 6GB.

**Kiểm tra RAM trước khi nạp model.** Thiếu RAM thì macOS ghi swap ra ổ hệ thống và có thể làm đầy ổ. Chương trình dừng sớm và báo rõ; `--force` để bỏ qua.

**Whisper turbo, không dùng bản nhỏ.** Trên 6 đoạn tiếng Việt thử nghiệm, turbo nghe đúng cả 6, còn bản small nghe sai nhiều chữ nên sẽ báo lỗi oan và bắt đọc lại vô ích.

**Chatterbox chạy CPU trên Mac.** Đo trên M4 16GB: CPU khoảng 10 bước/giây, MPS dưới 1 bước/giây khi bộ nhớ gần đầy. Đặt `VOICE_STUDIO_DEVICE=mps` để thử lại trên máy nhiều RAM hơn.

## Thêm một engine

1. Tạo `engines/ten_moi.py` có `name`, `model`, `languages`, `max_chars`, `sample_rate`, `load()` và `speak()`.
2. Khai báo trong `_ENGINES` ở `engines/__init__.py`, thêm model vào `models.toml`.
3. Thêm nhóm phụ thuộc trong `pyproject.toml`, đưa vào `conflicts` nếu cần, rồi chạy `uv lock`.

## Tham khảo

- [tts-audiobook-tool](https://github.com/zeropointnine/tts-audiobook-tool): kiểm tra bằng Whisper, giữ lần đọc ít lỗi nhất, quãng nghỉ theo cấu trúc, nền phòng thay cho im lặng tuyệt đối.
- [chatterbox-Audiobook](https://github.com/psdwizzard/chatterbox-Audiobook) và [ebook2audiobook](https://github.com/DrewThomasson/ebook2audiobook): lưu từng đoạn để làm tiếp, xuất M4B có chương.
- [Emilia2](https://arxiv.org/pdf/2611.13614): chia đoạn giảm lỗi đọc nhưng làm ngữ điệu bớt liền mạch, lý do repo gom câu dài nhất có thể trong một đoạn văn.
- [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) và [Chatterbox](https://huggingface.co/ResembleAI/chatterbox): thẻ model.
- [uv: dùng với PyTorch](https://docs.astral.sh/uv/guides/integration/pytorch/): khai báo nguồn và xung đột.
