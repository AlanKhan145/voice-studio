"""Turn lesson text into speakable chunks, and compare what was said with what was written."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from markdown_it import MarkdownIt
from num2words import num2words

# Seconds of silence after each kind of break.
PAUSE_CHUNK = 0.30
PAUSE_PARAGRAPH = 0.60
PAUSE_ITEM = 0.45
PAUSE_HEADING = 0.90

_UNITS = {
    "vi": {"%": "phần trăm", "$": "đô la", "₫": "đồng", "&": "và"},
    "en": {"%": "percent", "$": "dollars", "₫": "dong", "&": "and"},
}
_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "st", "vs", "etc", "e.g", "i.e", "no", "fig",
    "ts", "ths", "pgs", "gs", "bs", "tp", "tr", "v.v", "vd",
}  # fmt: skip


@dataclass(frozen=True)
class Block:
    text: str
    pause: float


@dataclass(frozen=True)
class Chunk:
    text: str  # as written, used for subtitles
    pause: float  # silence that follows, in seconds


# ---------------------------------------------------------------- markdown


def split_front_matter(source: str) -> tuple[dict[str, str], str]:
    match = re.match(r"\A---\n(.*?)\n---\n?", source, re.S)
    if not match:
        return {}, source
    pairs = (line.split(":", 1) for line in match[1].splitlines() if ":" in line)
    return {k.strip(): v.strip().strip("\"'") for k, v in pairs}, source[match.end() :]


def parse_markdown(source: str) -> list[Block]:
    """Keep what a teacher would read aloud. Code, tables, images and raw HTML are skipped."""
    source = re.sub(r"<!--\s*skip\s*-->.*?<!--\s*/skip\s*-->", "", source, flags=re.S)
    blocks: list[Block] = []
    heading = in_table = False
    lists = 0
    for token in MarkdownIt("commonmark").enable("table").parse(source):
        kind = token.type
        if kind == "heading_open":
            heading = True
        elif kind == "heading_close":
            heading = False
        elif kind in ("table_open", "table_close"):
            in_table = kind == "table_open"
        elif kind == "list_item_open":
            lists += 1
        elif kind == "list_item_close":
            lists -= 1
        elif kind == "html_block" and blocks:
            pause = re.search(r"<!--\s*pause\s+([\d.]+)\s*-->", token.content)
            if pause:
                blocks[-1] = Block(blocks[-1].text, float(pause[1]))
        elif kind == "inline" and not in_table:
            text = _inline_text(token.children or [])
            if text:
                pause_after = PAUSE_HEADING if heading else PAUSE_ITEM if lists else PAUSE_PARAGRAPH
                blocks.append(Block(text, pause_after))
    return blocks


def _inline_text(children) -> str:
    parts = []
    for child in children:
        if child.type in ("text", "code_inline"):
            parts.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            parts.append(" ")
    return re.sub(r"\s+", " ", "".join(parts)).strip()


# ---------------------------------------------------------------- chunking


def split_sentences(text: str) -> list[str]:
    sentences, start = [], 0
    for match in re.finditer(r"[.!?…]+[\"'”’)\]]*\s+", text):
        word = text[start : match.start()].rsplit(" ", 1)[-1].lower().strip("(\"'“‘")
        if match[0].startswith(".") and (word in _ABBREVIATIONS or len(word) == 1):
            continue
        sentences.append(text[start : match.end()].strip())
        start = match.end()
    if text[start:].strip():
        sentences.append(text[start:].strip())
    return sentences


def split_long(sentence: str, limit: int) -> list[str]:
    """Break an over-long sentence at clause marks, or between words as a last resort."""
    if len(sentence) <= limit:
        return [sentence]
    pieces: list[str] = []
    for clause in re.split(r"(?<=[,;:–—])\s+", sentence):
        for word_group in [clause] if len(clause) <= limit else _pack(clause.split(), limit):
            pieces.append(word_group)
    return _pack(pieces, limit)


def _pack(parts: list[str], limit: int) -> list[str]:
    packed: list[str] = []
    for part in parts:
        if packed and len(packed[-1]) + 1 + len(part) <= limit:
            packed[-1] += " " + part
        else:
            packed.append(part)
    return packed


def chunk_blocks(blocks: list[Block], limit: int) -> list[Chunk]:
    chunks = []
    for block in blocks:
        parts = [p for s in split_sentences(block.text) for p in split_long(s, limit)]
        packed = _pack(parts, limit)
        chunks += [Chunk(text, PAUSE_CHUNK) for text in packed[:-1]]
        chunks.append(Chunk(packed[-1], block.pause))
    return chunks


# ---------------------------------------------------------------- spoken form


def to_spoken(text: str, lang: str, pronunciation: dict[str, str] | None = None) -> str:
    """Write out numbers and symbols, and swap in the pronunciations the author asked for."""
    text = unicodedata.normalize("NFC", text)
    for word, said in (pronunciation or {}).items():
        text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", lambda _, s=said: s, text, flags=re.I)
    text = re.sub(r"https?://\S+", "", text)
    if lang in _UNITS:
        text = _expand_numbers(text, lang)
    return re.sub(r"\s+", " ", text).strip()


def _expand_numbers(text: str, lang: str) -> str:
    thousands, decimal = (".", ",") if lang == "vi" else (",", ".")
    point = "phẩy" if lang == "vi" else "point"
    units = _UNITS[lang]

    def words(number: str) -> str:
        return num2words(int(number), lang=lang)

    def clock(m: re.Match) -> str:
        minute = int(m[2])
        if lang == "vi":
            return f"{words(m[1])} giờ" + (f" {words(m[2])}" if minute else "")
        return f"{words(m[1])} " + (
            "o'clock" if minute == 0 else f"oh {words(m[2])}" if minute < 10 else words(m[2])
        )

    def number(m: re.Match) -> str:
        whole, _, fraction = m["number"].replace(thousands, "").partition(decimal)
        is_year = lang == "en" and re.fullmatch(r"(19|20)\d\d", m["number"]) and not m["unit"]
        said = num2words(int(whole), lang=lang, to="year") if is_year else words(whole)
        if fraction:
            said += f" {point} " + " ".join(words(digit) for digit in fraction)
        unit = m["unit"] or m["prefix"]
        return f"{said} {units[unit]}" if unit else said

    text = re.sub(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])", clock, text)
    t, d = re.escape(thousands), re.escape(decimal)
    text = re.sub(
        rf"(?P<prefix>[$₫])?(?<![\w.,])(?P<number>\d{{1,3}}(?:{t}\d{{3}})+(?:{d}\d+)?|\d+(?:{d}\d+)?)"
        rf"(?![\d]|[.,]\d)(?:\s?(?P<unit>[%$₫]))?",
        number,
        text,
    )
    return re.sub(r"\s&\s", f" {units['&']} ", text)


# ---------------------------------------------------------------- checking


def _words(text: str, lang: str) -> list[str]:
    text = to_spoken(text, lang).lower().replace("'", "").replace("’", "")
    return re.sub(r"[^\w\s]|_", " ", text).split()


def word_error_rate(expected: str, heard: str, lang: str) -> float:
    """Share of words that were wrong, missing or added. Numbers match however they are written."""
    want, got = _words(expected, lang), _words(heard, lang)
    if not want:
        return 0.0
    row = list(range(len(got) + 1))
    for i, w in enumerate(want, 1):
        previous, row[0] = row[0], i
        for j, g in enumerate(got, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (w != g))
    return row[-1] / len(want)
