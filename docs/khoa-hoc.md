# Soạn một khoá học

```
doc-sach/
├── course.toml
├── lessons/
│   ├── 01-gioi-thieu.md
│   └── 02-ghi-nho.md
├── build/      # tạm: các đoạn đã đọc, giữ lại để lần sau khỏi đọc lại
└── output/     # kết quả
    ├── 01-gioi-thieu.mp3
    ├── 01-gioi-thieu.srt
    ├── …
    ├── doc-sach.m4b
    └── report.md
```

## course.toml

```toml
title = "Đọc sách hiệu quả"   # bắt buộc
lang = "vi"                   # bắt buộc
voice = "giang-vien"          # bắt buộc, tên giọng đã lưu
author = "Tên giảng viên"
style = "natural"             # natural | calm | lively, hoặc mô tả tự do (mlx, voxcpm)
loudness = -19                # LUFS cho audio mono

[pronunciation]
"Otia" = "ô ti a"
"SQL" = "ét quy eo"
```

`natural` bám sát cách nói trong mẫu giọng nhất. Các kiểu khác đổi cảm xúc, đổi lại giọng có thể bớt giống.

## Bài học

Mỗi file `.md` hoặc `.txt` trong `lessons/` là một bài, xếp theo số ở đầu tên. Tên bài lấy từ `title` ở đầu file, nếu không có thì lấy tiêu đề `#` đầu tiên.

| Trong bài | Khi đọc |
|---|---|
| Tiêu đề, đoạn văn, danh sách | Đọc, nghỉ dài ngắn theo loại |
| `**đậm**`, `[chữ](link)` | Chỉ đọc phần chữ |
| Khối code, bảng, hình, HTML | Bỏ qua |
| `<!-- pause 1.5 -->` trên dòng riêng | Nghỉ 1,5 giây |
| `<!-- skip -->` … `<!-- /skip -->` | Bỏ qua phần ở giữa |
| `92%`, `1.250`, `3,5`, `8:30` | Tự viết thành chữ (tiếng Việt và tiếng Anh) |

Bảng và code không đọc được thành lời, nên hãy viết thêm một câu diễn giải nếu nội dung đó quan trọng.

## Quy trình nên làm

1. `voice-studio course check <khoá>` để xem số bài và thời lượng ước tính.
2. `voice-studio course build <khoá> --only 01` để nghe thử một bài. Chỉnh giọng, kiểu đọc và phát âm ở bước này.
3. `voice-studio course build <khoá>` để đọc toàn bộ. Dừng lúc nào cũng được, chạy lại sẽ làm tiếp.
4. Mở `output/report.md`, nghe lại những đoạn bị đánh dấu. Sửa câu chữ hoặc `[pronunciation]` rồi build lại: chỉ những đoạn đã sửa mới được đọc lại.

Kiểm tra bằng máy bắt được lỗi sai, thiếu, thừa chữ. Nó không đánh giá được ngữ điệu, nên trước khi phát hành vẫn cần người nghe lại.
