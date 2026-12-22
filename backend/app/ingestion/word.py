"""Converts a Word file to PDF, so that it can be indexed and shown like any other document.

Headings, lists, bold text and tables are kept. Pictures and equations are not, and page
breaks differ from Word's.
"""
import io
import zipfile
from html import escape

import docx
import pymupdf
from docx.table import Table

from app.ingestion.extract import UnreadablePdf
from app.ingestion.tables import clean, table_text, tidy

MAX_UNPACKED = 300 * 1024 * 1024


def _paragraph(p) -> str:
    text = clean(p.text)
    if not text:
        return ""
    style = (p.style.name if p.style is not None else "").lower()
    if style == "title":
        return f"<h1>{escape(text)}</h1>"
    if style.startswith("heading"):
        level = next((int(ch) for ch in style if ch.isdigit()), 1)
        return f"<h{min(level + 1, 4)}>{escape(text)}</h{min(level + 1, 4)}>"
    runs = [r for r in p.runs if r.text.strip()]
    if runs and all(r.bold for r in runs) and len(text.split()) <= 14:  # a heading typed as bold text
        return f"<h3>{escape(text)}</h3>"
    numbered = p._p.pPr is not None and p._p.pPr.numPr is not None
    return f"<p>{'• ' if numbered or 'list' in style else ''}{escape(text)}</p>"


def _table(table: Table) -> str:
    # One line per row, with column names, so that rows stay readable in search results.
    columns, rows = tidy([[cell.text for cell in row.cells] for row in table.rows])
    lines = table_text("", columns, rows).split("\n") if rows else [" | ".join(columns)]
    return "".join(f"<p>{escape(line)}</p>" for line in lines if line.strip())


def word_to_pdf(data: bytes) -> tuple[bytes, int]:
    """The PDF, and the number of pictures that were left out."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > MAX_UNPACKED:
                raise UnreadablePdf("This Word file is too large.")
        document = docx.Document(io.BytesIO(data))
    except UnreadablePdf:
        raise
    except Exception as e:
        raise UnreadablePdf("This file could not be opened as a Word document (.docx).") from e
    body = "".join(_table(i) if isinstance(i, Table) else _paragraph(i) for i in document.iter_inner_content())
    if not body:
        raise UnreadablePdf("No text was found in this Word file.")
    story = pymupdf.Story(f"<body style='font-family:sans-serif;font-size:11px'>{body}</body>")
    out, page = io.BytesIO(), pymupdf.paper_rect("a4")
    writer, more = pymupdf.DocumentWriter(out), 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (56, 56, -56, -56))
        story.draw(device)
        writer.end_page()
    writer.close()
    return out.getvalue(), len(document.inline_shapes)
