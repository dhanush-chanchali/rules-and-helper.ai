"""Extraction for PDFs with an unknown layout.

Headings are recognised by how they differ from the body text (size, weight, colour,
numbering), and repeated headers and footers are dropped.
"""
import re
from collections import Counter
from dataclasses import dataclass

import pymupdf

from app.ingestion.tables import clean

BULLET = re.compile(r"^(?:[•●▪■◦○‣∙·►➢✓❖\uf0b7\uf0a7\uf0d8]|[-–—](?=\s))\s*")
NUMBERED_HEADING = re.compile(r"^(?:(?:chapter|section|article|part|annexure|appendix)\s+[\dIVXA-Z]+|\d+(?:\.\d+)*\.?|[IVX]+\.)\s+\S", re.I)
LIST_ITEM = re.compile(r"^(?:\(?[a-z]\)|\(?[ivx]+\)|\(?\d{1,2}[.)])\s", re.I)


@dataclass
class TextLine:
    page: int
    rect: pymupdf.Rect
    text: str
    size: float
    bold: bool
    color: int
    bullet: bool = False
    bold_start: bool = False


def read_lines(page: pymupdf.Page, skip: list[pymupdf.Rect]) -> list[TextLine]:
    """Lines in reading order. The PDF's own block order is kept, so columns stay separate."""
    lines: list[TextLine] = []
    for block in page.get_text("dict", sort=False)["blocks"]:
        for raw in block.get("lines", []):
            spans = [s for s in raw["spans"] if s["text"].strip()]
            rect = pymupdf.Rect(raw["bbox"])
            middle = (rect.tl + rect.br) / 2
            if not spans or any(middle in area for area in skip):
                continue
            weight = sum(len(s["text"]) for s in spans)
            is_bold = lambda s: "bold" in s["font"].lower() or "black" in s["font"].lower() or bool(s["flags"] & 16)
            text = clean(" ".join(s["text"] for s in spans)) if len(spans) == 1 else clean("".join(s["text"] for s in raw["spans"]))
            main = max(spans, key=lambda s: len(s["text"]))
            line = TextLine(page.number + 1, rect, text, round(main["size"], 1),
                            sum(len(s["text"]) for s in spans if is_bold(s)) > 0.9 * weight, main["color"],
                            bold_start=is_bold(spans[0]))
            if found := BULLET.match(line.text):
                line.bullet, line.text = True, line.text[found.end():]
            last = lines[-1] if lines else None
            if last and abs(last.rect.y1 - rect.y1) < 4 and rect.x0 >= last.rect.x0 and rect.x0 - last.rect.x1 < 40:
                if not last.text:  # the bullet sign was a line of its own
                    line.bullet, line.rect = True, last.rect | rect
                    lines[-1] = line
                else:
                    last.text, last.rect, last.bold = clean(f"{last.text} {line.text}"), last.rect | rect, last.bold and line.bold
                continue
            lines.append(line)
    # A bullet sign that comes after its text in the file.
    for sign in [l for l in lines if not l.text and l.bullet]:
        near = [l for l in lines if l.text and l.rect.x0 > sign.rect.x0 and abs(l.rect.y0 - sign.rect.y0) < 7]
        if near:
            min(near, key=lambda l: abs(l.rect.y0 - sign.rect.y0)).bullet = True
    return [l for l in lines if l.text]


def drop_running_text(pages: list[list[TextLine]], heights: list[float]) -> list[list[TextLine]]:
    """Remove headers, footers and page numbers: text repeated in the margins of many pages."""
    shape = lambda l: re.sub(r"\d+", "#", l.text.lower())
    margin = lambda l, h: l.rect.y1 < h * 0.1 or l.rect.y0 > h * 0.9
    seen = Counter(k for lines, h in zip(pages, heights) for k in {shape(l) for l in lines if margin(l, h)})
    needed = max(3, len(pages) * 0.4)
    return [[l for l in lines if not (margin(l, h) and (seen[shape(l)] >= needed or re.fullmatch(r"(?:page\s*)?\d+(?:\s*(?:/|of)\s*\d+)?", l.text, re.I)))]
            for lines, h in zip(pages, heights)]


class HeadingFinder:
    def __init__(self, pages: list[list[TextLine]]):
        sizes, colors, bold = Counter(), Counter(), 0
        for line in (l for lines in pages for l in lines):
            sizes[line.size] += len(line.text)
            colors[line.color] += len(line.text)
            bold += line.bold * len(line.text)
        self.body = sizes.most_common(1)[0][0] if sizes else 10
        self.color = colors.most_common(1)[0][0] if colors else 0
        self.body_is_bold = bold > sum(sizes.values()) / 2

    def level(self, line: TextLine) -> int:
        """0 = not a heading, 1 = section, 2 = subsection."""
        text = line.text
        if line.bullet or len(text) > 110 or len(text.split()) > 14 or not re.search(r"[A-Za-z]{2}", text):
            return 0
        if text.endswith((".", ",", ";")) and not NUMBERED_HEADING.match(text):
            return 0
        larger = line.size >= self.body * 1.12
        bold = line.bold and not self.body_is_bold
        if larger and (bold or line.size >= self.body * 1.25 or line.color != self.color):
            return 1
        if bold or line.color != self.color and line.size >= self.body:
            if re.match(r"\d+\.\d", text) or text.endswith(":"):
                return 2
            return 1 if NUMBERED_HEADING.match(text) or text.isupper() or line.color != self.color else 2
        return 1 if larger and NUMBERED_HEADING.match(text) else 0


def starts_unit(line: TextLine, prev: TextLine | None) -> bool:
    if prev is None or line.bullet or LIST_ITEM.match(line.text) or re.match(r"Q\s*\d*[:.]", line.text):
        return True
    ends = prev.text.endswith((".", ":", ";", "?", "!"))
    if line.page != prev.page or line.rect.y0 < prev.rect.y0:  # new page or column
        return ends
    gap = line.rect.y0 - prev.rect.y1
    return gap > 0.7 * prev.rect.height or (ends and line.bold_start and not prev.bold)
