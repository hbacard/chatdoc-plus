"""Cut pages into passages. A passage never crosses a page: citations stay exact."""

import re
from dataclasses import dataclass

CHUNK_CHARS = 1100
OVERLAP_CHARS = 150
MIN_SECTION_CHARS = 250  # shorter sections stay with the next one

_HEADING = re.compile(r"^#{1,6} +(.+)$", re.MULTILINE)
# Where to cut, best first: paragraph, line, sentence, word.
_BREAKS = ("\n\n", "\n", ". ", "? ", "! ", "; ", " ")


@dataclass
class Chunk:
    page: int  # 1-based
    start: int  # offsets in the page's text
    end: int
    section: str  # last heading seen, if any


def _cut(text: str, start: int, size: int) -> int:
    limit = start + size
    if limit >= len(text):
        return len(text)
    for mark in _BREAKS:
        at = text.rfind(mark, start + size // 2, limit)
        if at != -1:
            return at + len(mark)
    return limit


def _overlap_start(text: str, end: int, overlap: int) -> int:
    """Start the next passage a little before the end of this one, at the start of a word."""
    at = text.find(" ", max(end - overlap, 0), end)
    return at + 1 if at != -1 else end


def chunk_pages(
    pages: list[str], size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS
) -> list[Chunk]:
    chunks: list[Chunk] = []
    section = ""
    for number, text in enumerate(pages, start=1):
        headings = [(m.start(), m[1].strip()) for m in _HEADING.finditer(text)]
        start = 0
        while start < len(text):
            end = _cut(text, start, size)
            # Keep a short tail with its passage instead of indexing a fragment.
            if len(text) - end < overlap:
                end = len(text)
            # A new section starts a new passage: it is a new subject.
            heading = next((at for at, _ in headings if at >= start + MIN_SECTION_CHARS), end)
            at_heading = heading < end
            end = min(end, heading)
            begin, stop = start, end
            while begin < stop and text[begin].isspace():
                begin += 1
            while stop > begin and text[stop - 1].isspace():
                stop -= 1
            for at, title in headings:
                if at <= begin:
                    section = title
            if stop > begin:
                chunks.append(Chunk(number, begin, stop, section))
            if end >= len(text):
                break
            start = end if at_heading else max(_overlap_start(text, end, overlap), start + 1)
        if headings:
            section = headings[-1][1]
    return chunks
