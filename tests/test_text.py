import pytest

from voice_studio.text import (
    PAUSE_HEADING,
    chunk_blocks,
    parse_markdown,
    split_front_matter,
    split_sentences,
    to_spoken,
    word_error_rate,
)


@pytest.mark.parametrize(
    ("lang", "text", "spoken"),
    [
        ("vi", "Tăng 92%", "Tăng chín mươi hai phần trăm"),
        ("vi", "Nặng 3,5 cân", "Nặng ba phẩy năm cân"),
        ("vi", "Có 1.250 người", "Có một nghìn hai trăm năm mươi người"),
        ("vi", "Lúc 8:30 sáng", "Lúc tám giờ ba mươi sáng"),
        ("vi", "Lúc 9:00.", "Lúc chín giờ."),
        ("en", "It's at 92%.", "It's at ninety-two percent."),
        (
            "en",
            "In 2026, $5 and 3.5 GB",
            "In twenty twenty-six, five dollars and three point five GB",
        ),
        ("en", "Read 1,200 pages", "Read one thousand, two hundred pages"),
        ("en", "R&D and Q & A", "R&D and Q and A"),
        ("vi", "Dùng MP3 và bản 1.2.3", "Dùng MP3 và bản 1.2.3"),
    ],
)
def test_to_spoken(lang, text, spoken):
    assert to_spoken(text, lang) == spoken


def test_pronunciation_replaces_whole_words_only():
    said = to_spoken("AI giúp ai? OpenAI và AI.", "vi", {"AI": "ây-ai"})
    assert said == "ây-ai giúp ây-ai? OpenAI và ây-ai."


def test_markdown_keeps_only_what_is_read_aloud():
    source = """# Bài 1

Xem **tài liệu** tại [trang chủ](https://example.com) nhé.

<!-- pause 2 -->

```python
print("không đọc")
```

| a | b |
|---|---|
| 1 | 2 |

<!-- skip -->
Ghi chú riêng.
<!-- /skip -->

- Ý một
- Ý hai
"""
    blocks = parse_markdown(source)
    assert [b.text for b in blocks] == [
        "Bài 1",
        "Xem tài liệu tại trang chủ nhé.",
        "Ý một",
        "Ý hai",
    ]
    assert blocks[0].pause == PAUSE_HEADING
    assert blocks[1].pause == 2


def test_front_matter():
    assert split_front_matter('---\ntitle: "Mở đầu"\n---\nNội dung') == (
        {"title": "Mở đầu"},
        "Nội dung",
    )
    assert split_front_matter("Nội dung") == ({}, "Nội dung")


def test_sentences_ignore_abbreviations_and_decimals():
    text = "TS. Lan ở TP. Huế. Giá 3.5 triệu! Thật sao? Đúng."
    assert split_sentences(text) == ["TS. Lan ở TP. Huế.", "Giá 3.5 triệu!", "Thật sao?", "Đúng."]


def test_chunks_respect_limit_and_lose_nothing():
    source = "Câu ngắn. " + "từ " * 60 + "hết. " + "Một vế, hai vế, " * 12 + "xong."
    chunks = chunk_blocks(parse_markdown(source), 80)
    assert all(len(c.text) <= 80 for c in chunks)
    assert " ".join(c.text for c in chunks).split() == source.split()


def test_word_error_rate():
    assert (
        word_error_rate("Right now it's at ninety-two percent", "right now, its at 92%.", "en") == 0
    )
    assert word_error_rate("một hai ba bốn", "một hai bốn", "vi") == 0.25
    assert word_error_rate("một hai", "", "vi") == 1
