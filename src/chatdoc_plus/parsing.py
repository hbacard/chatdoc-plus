"""Turn a file into pages of plain text."""

import csv
import io
import re
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import PurePath

from .errors import AppError

# Formats without pages are cut into parts of about this many characters.
PART_CHARS = 6000

# PDFium is not thread-safe.
_pdf_lock = threading.Lock()


@dataclass
class ParsedDocument:
    pages: list[str]
    unit: str  # what a page is called: "page", "slide" or "part"


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    # PDFium marks a word broken at the end of a line with U+FFFE or U+0002.
    text = re.sub("[\ufffe\x02]\n?", "", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def split_parts(text: str, size: int = PART_CHARS) -> list[str]:
    """Cut text at paragraph boundaries into parts of about `size` characters."""
    parts: list[str] = []
    current = ""
    for block in re.split(r"\n\n+", clean(text)):
        while len(block) > size:  # a single huge paragraph
            cut = max(block.rfind("\n", 0, size), block.rfind(" ", 0, size))
            cut = cut if cut > size // 2 else size
            if current:
                parts.append(current)
                current = ""
            parts.append(block[:cut].strip())
            block = block[cut:].strip()
        if current and len(current) + len(block) > size:
            parts.append(current)
            current = ""
        current = f"{current}\n\n{block}" if current else block
    if current:
        parts.append(current)
    return parts


def _parse_pdf(data: bytes) -> ParsedDocument:
    import pypdfium2 as pdfium

    with _pdf_lock:
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as exc:
            if "password" in str(exc).lower():
                raise AppError("pdf_encrypted", "This PDF is password-protected") from exc
            raise
        try:
            pages = []
            for page in pdf:
                text_page = page.get_textpage()
                pages.append(clean(text_page.get_text_bounded()))
                text_page.close()
                page.close()
        finally:
            pdf.close()
    if not any(pages):
        raise AppError(
            "no_text", "No text in this PDF. It is probably a scan: run it through OCR first."
        )
    return ParsedDocument(pages, "page")


def _table(rows: Iterable[Iterable[str]]) -> str:
    return "\n".join(" | ".join(" ".join(cell.split()) for cell in row) for row in rows)


def _parse_docx(data: bytes) -> ParsedDocument:
    import docx
    from docx.table import Table

    blocks = []
    for item in docx.Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(item, Table):
            blocks.append(_table([cell.text for cell in row.cells] for row in item.rows))
            continue
        style = (item.style.name or "") if item.style else ""
        level = re.fullmatch(r"Heading (\d)", style)
        prefix = "#" * int(level[1]) + " " if level else "# " if style == "Title" else ""
        if item.text.strip():
            blocks.append(prefix + item.text)
    return ParsedDocument(split_parts("\n\n".join(blocks)), "part")


def _parse_pptx(data: bytes) -> ParsedDocument:
    import pptx

    slides = []
    for slide in pptx.Presentation(io.BytesIO(data)).slides:
        blocks = []
        title = slide.shapes.title
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                is_title = title is not None and shape.shape_id == title.shape_id
                blocks.append(("# " if is_title else "") + shape.text_frame.text)
            elif getattr(shape, "has_table", False):
                blocks.append(_table([cell.text for cell in row.cells] for row in shape.table.rows))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            blocks.append(slide.notes_slide.notes_text_frame.text)
        slides.append(clean("\n\n".join(blocks)))
    return ParsedDocument(slides, "slide")


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _parse_html(data: bytes) -> ParsedDocument:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(data, "html.parser")
    for tag in soup(["script", "style", "noscript", "template", "nav", "footer", "svg"]):
        tag.decompose()
    for heading in soup(["h1", "h2", "h3", "h4"]):
        heading.insert(0, "\n\n" + "#" * int(heading.name[1]) + " ")
    for block in soup(["p", "li", "tr", "div", "section", "h1", "h2", "h3", "h4", "pre"]):
        block.append("\n\n" if block.name in {"p", "h1", "h2", "h3", "h4"} else "\n")
    return ParsedDocument(split_parts((soup.body or soup).get_text()), "part")


def _parse_csv(data: bytes) -> ParsedDocument:
    text = _decode(data)
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(text[:4096], ",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [row for row in csv.reader(io.StringIO(text), dialect) if any(row)]
    if not rows:
        return ParsedDocument([], "part")
    # Repeat the column names on each row, so that a row still makes sense on its own.
    header, *body = rows
    lines = [
        "; ".join(f"{name}: {value}" for name, value in zip(header, row, strict=False) if value)
        for row in body
    ]
    return ParsedDocument(split_parts("\n\n".join(lines or [_table(rows)])), "part")


def _parse_text(data: bytes) -> ParsedDocument:
    return ParsedDocument(split_parts(_decode(data)), "part")


PARSERS: dict[str, Callable[[bytes], ParsedDocument]] = {
    ".pdf": _parse_pdf,
    ".docx": _parse_docx,
    ".pptx": _parse_pptx,
    ".html": _parse_html,
    ".htm": _parse_html,
    ".csv": _parse_csv,
    ".tsv": _parse_csv,
    ".md": _parse_text,
    ".markdown": _parse_text,
    ".rst": _parse_text,
    ".tex": _parse_text,
    ".txt": _parse_text,
}


def parse(name: str, data: bytes) -> ParsedDocument:
    suffix = PurePath(name).suffix.lower()
    parser = PARSERS.get(suffix)
    if parser is None:
        supported = ", ".join(sorted(PARSERS))
        raise AppError("unsupported", f"Unsupported file type. Supported: {supported}")
    try:
        document = parser(data)
    except AppError:
        raise
    except Exception as exc:
        raise AppError("unreadable", f"This file could not be read ({type(exc).__name__})") from exc
    if not any(document.pages):
        raise AppError("no_text", "No text found in this file")
    return document
