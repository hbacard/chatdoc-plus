import io
from itertools import pairwise

import docx
import pptx
import pypdfium2 as pdfium
import pytest

from chatdoc_plus.chunking import chunk_pages
from chatdoc_plus.errors import AppError
from chatdoc_plus.grounding import Passages, strip_citations
from chatdoc_plus.index import index_key
from chatdoc_plus.ingest import parse_overview
from chatdoc_plus.llm import LLM
from chatdoc_plus.parsing import PART_CHARS, parse, split_parts
from chatdoc_plus.settings import Settings
from chatdoc_plus.sparse import document_vector, query_vector, tokenize
from chatdoc_plus.store import Store


def passage(page: int) -> dict:
    fields = {"source_id": "s", "source_name": "a.pdf", "unit": "page", "color": 0}
    return {**fields, "page": page, "start": 0, "stop": 9, "text": f"text {page}"}


# Parsing


def test_docx_keeps_headings_and_tables():
    document = docx.Document()
    document.add_heading("Results", level=1)
    document.add_paragraph("It works.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "speed", "12"
    file = io.BytesIO()
    document.save(file)
    assert parse("a.docx", file.getvalue()).pages == ["# Results\n\nIt works.\n\nspeed | 12"]


def test_pptx_has_one_page_per_slide():
    deck = pptx.Presentation()
    for title in ("One", "Two"):
        deck.slides.add_slide(deck.slide_layouts[5]).shapes.title.text = title
    file = io.BytesIO()
    deck.save(file)
    document = parse("a.pptx", file.getvalue())
    assert (document.unit, document.pages) == ("slide", ["# One", "# Two"])


def test_pdf_without_text_is_refused():
    pdf = pdfium.PdfDocument.new()
    pdf.new_page(200, 200)
    file = io.BytesIO()
    pdf.save(file)
    with pytest.raises(AppError) as error:
        parse("scan.pdf", file.getvalue())
    assert error.value.code == "no_text"


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("a.exe", b"x", "unsupported"),
        ("a.pdf", b"not a pdf", "unreadable"),
        ("a.txt", b" ", "no_text"),
    ],
)
def test_bad_files_are_refused(name, data, code):
    with pytest.raises(AppError) as error:
        parse(name, data)
    assert error.value.code == code


def test_html_drops_scripts():
    page = b"<html><body><h2>Title</h2><script>evil()</script><p>Hello <b>you</b></p></body></html>"
    assert parse("a.html", page).pages == ["## Title\n\nHello you"]


def test_csv_rows_carry_their_column_names():
    assert parse("a.csv", b"city;pop\nLyon;520000\n").pages == ["city: Lyon; pop: 520000"]


def test_latin1_text():
    assert parse("a.txt", "déjà vu".encode("cp1252")).pages == ["déjà vu"]


def test_long_text_is_split_without_loss():
    text = "\n\n".join(f"Paragraph {i} " + "word " * 100 for i in range(60)) + "\n\n" + "x" * 15000
    parts = split_parts(text)
    assert all(len(part) <= PART_CHARS for part in parts)
    assert "".join("".join(parts).split()) == "".join(text.split())


# Chunking


def test_chunks_cover_the_page_and_point_to_exact_text():
    page = "# Intro\n\n" + " ".join(f"Sentence number {i} is here." for i in range(200))
    chunks = chunk_pages([page, "", "Second page."])
    first = [c for c in chunks if c.page == 1]
    assert len(first) > 3
    for before, after in pairwise(first):
        assert after.start <= before.end  # no hole
        assert after.start > before.start
    assert first[0].start == 0 and first[-1].end == len(page)
    assert chunks[-1].page == 3 and chunks[-1].section == "Intro"


def test_a_section_starts_a_new_chunk():
    page = "# One\n\n" + "a " * 200 + "\n\n# Two\n\n" + "b " * 200
    first, second = chunk_pages([page])
    assert (first.section, second.section) == ("One", "Two")
    assert page[second.start :].startswith("# Two")


def test_chunking_text_without_spaces_ends():
    assert chunk_pages(["x" * 10_000])[-1].end == 10_000


# Keyword vectors


def test_tokens_ignore_accents_plurals_and_stopwords():
    assert tokenize("Les Forêts de l'été") == ["foret", "ete"]


def test_sparse_vectors_share_indices():
    assert set(query_vector("volcano").indices) <= set(document_vector("A volcano erupts").indices)


# Citations


def test_citations_are_renumbered_and_unknown_ones_dropped():
    passages = Passages()
    for page in (1, 2, 3):
        passages.add(passage(page))
    text, citations = passages.finish("B [3]. A [1, 3]. Fake [9]. Odd 【2†source】")
    assert text == "B [1]. A [2][1]. Fake. Odd [3]"
    assert [(c["n"], c["page"]) for c in citations] == [(1, 3), (2, 1), (3, 2)]


def test_code_formulas_and_links_are_not_citations():
    passages = Passages()
    passages.add(passage(1))
    text = "`a[1]` and $[1]$ and [1](http://x)\n```\nb[1]\n```"
    assert passages.finish(text) == (text, [])


def test_prices_are_not_formulas():
    passages = Passages()
    passages.add(passage(1))
    assert passages.finish("From $5 [1] to $6")[1]


def test_same_passage_keeps_its_number():
    passages = Passages()
    assert passages.add(passage(1)) == (1, True)
    assert passages.add(passage(1)) == (1, False)


def test_strip_citations():
    assert strip_citations("Yes [1][2]. `a[1]`") == "Yes. `a[1]`"


# Overview


@pytest.mark.parametrize("mark", ["? ", "1. ", "- ", "- ? ", "2) "])
def test_overview_accepts_the_formats_small_models_use(mark):
    text = f"About bread.\nIt is good.\n\n{mark}What is it?\n{mark}**Who?**"
    assert parse_overview(text) == ("About bread. It is good.", ["What is it?", "Who?"])


# Embedding models


@pytest.mark.parametrize(
    ("model", "prefixed"),
    [
        ("nomic-embed-text", True),
        ("nomic-ai/nomic-embed-text-v1.5", True),
        ("Qwen/Qwen3-Embedding-0.6B", True),
        ("embeddinggemma:300m", True),
        ("bge-m3", False),
    ],
)
def test_embedding_prefixes(model, prefixed, tmp_path):
    llm = LLM(Settings(embed_model=model), Store(tmp_path / "x.db"))
    assert bool(llm._prefixes()[1]) is prefixed


def test_each_embedding_model_has_its_own_collection():
    keys = {index_key(Settings(embed_model=m)) for m in ("bge-m3", "bge-m3:latest", "bge_m3")}
    assert len(keys) == 2
