import io
import re

import pymupdf
import pytest


def test_every_page_is_indexed(chunks):
    assert {p for c in chunks for p in c.pages} == set(range(1, 29))


def test_almost_all_words_of_the_pdf_are_indexed(chunks, settings):
    """Guards against text silently lost during extraction."""
    indexed = re.sub(r"\W", "", " ".join(c.section + c.subsection + c.text for c in chunks))
    missing = []
    for page in pymupdf.open(settings.pdf_path):
        for x0, y0, x1, y1, word, *_ in page.get_text("words"):
            token = re.sub(r"\W", "", word)
            if 60 < y0 < 795 and len(token) > 3 and token not in indexed:
                missing.append((page.number + 1, word))
    assert len(missing) <= 5, missing


def test_chunks_have_section_and_valid_boxes(chunks):
    for c in chunks:
        assert c.section and c.text
        for s in c.segments:
            x0, y0, x1, y1 = s.bbox
            assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1


def test_table_rows_keep_their_headers(chunks):
    table = next(c for c in chunks if c.subsection == "(i) Absolute Grading" and c.content_type == "table")
    assert "Letter Grade: A | Grade Point: 8 | Percentage of marks: 70 - 79" in table.text


def test_penalty_stays_with_its_clause_across_a_page_break(chunks):
    clause = next(c for c in chunks if c.text.startswith("Clause 3"))
    assert "Rs. 1000" in clause.text and clause.pages == [20, 21]


def test_table_transcription_matches_ocr(settings, sidecar):
    """OCR misses some single letters, but whatever it reads clearly must match."""
    ocrmac = pytest.importorskip("ocrmac.ocrmac", reason="OCR cross-check needs macOS")
    from PIL import Image
    doc = pymupdf.open(settings.pdf_path)
    squash = lambda t: re.sub(r"[^a-z0-9+]", "", t.lower())
    for table in sidecar["tables"]:
        pix = doc[table["page"] - 1].get_pixmap(clip=pymupdf.Rect(table["bbox"]), dpi=300)
        words = ocrmac.OCR(Image.open(io.BytesIO(pix.tobytes("png"))), language_preference=["en-US"]).recognize()
        expected = squash(" ".join([*table["columns"], *(v for row in table["rows"] for v in row)]))
        read = [w for w, *_ in words if not re.search(r"marks\s*[<>]|mean", w)]  # formulas: OCR garbles μ and σ
        assert len(read) >= 5
        assert not [w for line in read for w in line.split() if squash(w) not in expected], table["title"]
