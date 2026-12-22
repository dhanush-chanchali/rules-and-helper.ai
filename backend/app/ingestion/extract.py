"""PDF -> ordered text units (a bullet, paragraph, clause or table) with positions.

Two layouts are supported. Any PDF is read with the rules in generic.py, unless it is
recognised as a KLH regulations handbook, which can be read more precisely: it marks every section heading in orange, and subsection headings are
bold lines at the left margin that end in a colon. We rely on that instead of
guessing the structure from the text.
"""
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from app.ingestion import generic, ocr
from app.ingestion.tables import clean, table_text, tidy
from app.models.schemas import Segment

HEADING_COLOR = 0xFF4500
BODY_COLOR = 0x000000
HEADER_BOTTOM, FOOTER_TOP = 42, 800
LEFT_MARGIN = 60
PARAGRAPH_GAP = 19
MIN_HEADINGS = 5  # orange headings needed to recognise the KLH layout


@dataclass
class Line:
    page: int
    rect: pymupdf.Rect
    text: str
    bold_start: bool
    all_bold: bool
    heading: bool
    bullet: bool = False


@dataclass
class Unit:
    section: str
    subsection: str
    text: str
    segments: list[Segment]
    content_type: str = "paragraph"
    standalone: bool = False
    rects: list[tuple[int, pymupdf.Rect]] = field(default_factory=list)


def _page_lines(page: pymupdf.Page, skip: list[pymupdf.Rect]) -> list[Line]:
    """Return visual lines top to bottom, with bullets attached to their line."""
    spans, bullets = [], []
    for block in page.get_text("dict")["blocks"]:
        for raw in block.get("lines", []):
            for span in raw["spans"]:
                rect = pymupdf.Rect(span["bbox"])
                if not span["text"].strip():
                    continue
                if rect.y0 < HEADER_BOTTOM or rect.y0 > FOOTER_TOP:
                    continue
                if any(rect.tl in area for area in skip):
                    continue
                if span["color"] not in (BODY_COLOR, HEADING_COLOR):  # blue page titles
                    continue
                (bullets if span["text"].strip() == "•" else spans).append((rect, span))

    # Group spans that share a baseline.
    rows: list[list] = []
    for rect, span in sorted(spans, key=lambda s: (s[0].y1, s[0].x0)):
        if rows and abs(rows[-1][0][0].y1 - rect.y1) < 4:
            rows[-1].append((rect, span))
        else:
            rows.append([(rect, span)])

    lines = []
    for row in rows:
        row.sort(key=lambda s: s[0].x0)
        rect = pymupdf.Rect(row[0][0])
        for r, _ in row[1:]:
            rect |= r
        bold = ["Bold" in s["font"] for _, s in row]
        lines.append(Line(
            page=page.number + 1, rect=rect,
            text=clean(" ".join(s["text"] for _, s in row)),
            bold_start=bold[0], all_bold=all(bold),
            heading=row[0][1]["color"] == HEADING_COLOR,
        ))
    for rect, _ in bullets:
        near = [l for l in lines if l.rect.x0 > rect.x0 and abs(l.rect.y0 - rect.y0) < 7]
        if near:
            min(near, key=lambda l: abs(l.rect.y0 - rect.y0)).bullet = True
    return [l for l in lines if l.text]


def _starts_unit(line: Line, prev: Line | None, section: str) -> bool:
    if section == "FAQs":
        return line.text.startswith("Q:")
    if section == "Malpractice penalty policy":  # keep each penalty with its clause
        return bool(re.match(r"Clause \d", line.text)) or prev is None
    if line.bullet or prev is None or re.match(r"\([a-z]\) ", line.text):
        return True
    if line.page != prev.page:
        return line.bold_start  # otherwise a sentence carried over the page break
    return line.bold_start and not prev.all_bold or line.rect.y0 - prev.rect.y0 > PARAGRAPH_GAP


def _segments(rects, sizes) -> list[Segment]:
    merged: dict[int, pymupdf.Rect] = {}
    for page, rect in rects:
        merged[page] = merged[page] | rect if page in merged else pymupdf.Rect(rect)
    out = []
    for page, r in merged.items():
        w, h = sizes[page]
        out.append(Segment(page=page, bbox=(r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h)))
    return out


@dataclass
class Extraction:
    units: list[Unit]
    page_count: int
    printed_offset: int | None  # printed page number minus PDF page number
    ocr_pages: list[int]  # pages where pictures were read by text recognition
    unread_pages: list[int]  # pages with pictures or cells that could not be read


class UnreadablePdf(ValueError):
    """The file cannot be used; the message is shown to the user."""


def _printed_offset(doc: pymupdf.Document) -> int | None:
    """Find the page number in the margins; it must agree on most pages."""
    votes: Counter = Counter()
    for page in doc:
        h, found = page.rect.height, set()
        for x0, y0, x1, y1, word, *_ in page.get_text("words"):
            if (y1 < h * 0.1 or y0 > h * 0.9) and re.fullmatch(r"\d{1,4}", word):
                found.add(int(word) - page.number - 1)
        votes.update(found)
    if votes:
        offset, count = votes.most_common(1)[0]
        if count >= max(2, 0.6 * len(doc)):
            return offset
    return None


def image_digest(doc: pymupdf.Document, page_number: int, area: pymupdf.Rect) -> str:
    """Fingerprint of the picture shown in this area, or an empty string."""
    for info in doc[page_number - 1].get_image_info(hashes=True):
        if abs(pymupdf.Rect(info["bbox"]) & area) > 0.8 * abs(area):
            return info["digest"].hex()
    return ""


def _pictures(page: pymupdf.Page) -> list[tuple[pymupdf.Rect, str]]:
    """Pictures large enough to contain rules (not logos or symbols)."""
    minimum = 0.03 * abs(page.rect)
    return [(pymupdf.Rect(i["bbox"]) & page.rect, i["digest"].hex()) for i in page.get_image_info(hashes=True)
            if abs(pymupdf.Rect(i["bbox"]) & page.rect) > minimum]


def _table_units(section: str, subsection: str, title: str, columns, rows, page: int, area, kind="table", size=4) -> list[Unit]:
    return [Unit(section, subsection, table_text(title, columns, rows[i:i + size]), [], kind, True, [(page, pymupdf.Rect(area))])
            for i in range(0, len(rows), size)]


def extract(pdf_path: Path, tables_path: Path) -> Extraction:
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as e:
        raise UnreadablePdf("This file could not be opened as a PDF.") from e
    if doc.needs_pass:
        raise UnreadablePdf("This PDF is password protected. Upload a copy without a password.")
    if len(doc) == 0:
        raise UnreadablePdf("This PDF has no pages.")
    is_official = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()
    sidecar = json.loads(tables_path.read_text(encoding="utf-8"))
    known = sidecar["tables"] if sidecar["pdf_sha256"] == is_official else []
    by_image = {t["image_digest"]: t for t in sidecar["tables"] if t.get("image_digest")}

    headings = sum(s["color"] == HEADING_COLOR for p in doc for b in p.get_text("dict")["blocks"]
                   for l in b.get("lines", []) for s in l["spans"][:1])
    reader = _KlhReader() if headings >= MIN_HEADINGS else _GenericReader(doc)
    units, ocr_pages, unread_pages = [], set(), set()

    for page in doc:
        number = page.number + 1
        exact = [t for t in known if t["page"] == number]
        placed = [(t, pymupdf.Rect(t["bbox"])) for t in exact]
        pictures = [(area, digest) for area, digest in _pictures(page) if not any(area.intersects(a) for _, a in placed)]
        for area, digest in list(pictures):  # an updated handbook may reuse a picture we have transcribed
            if digest in by_image:
                placed.append((by_image[digest], area))
                pictures.remove((area, digest))
        skip = [area for _, area in placed]
        native = [t for t in page.find_tables().tables if not any(pymupdf.Rect(t.bbox).intersects(a) for a in skip)]
        native = [t for t in native if t.row_count > 1 and t.col_count > 1]
        skip += [pymupdf.Rect(t.bbox) for t in native]

        reader.read(page, skip, units)
        section, subsection = reader.section, reader.subsection
        for table in native:
            where = reader.heading_at(number, table.bbox[1]) or (section, subsection)
            columns, rows = tidy(table.extract())
            units += _table_units(*where, f"Table: {where[1] or where[0]}", columns, rows, number, table.bbox)
        for t, area in placed:
            units += _table_units(t["section"], t["subsection"], t["title"], t["columns"], t["rows"], number, area, size=99)
        for area, _ in pictures:
            text_inside = page.get_text(clip=area).strip()
            if len(text_inside) > 40:  # a background or a scan that already has a text layer
                continue
            if not ocr.available():
                unread_pages.add(number)
                continue
            table, lines = ocr.read_area(page, area)
            where = reader.heading_at(number, area.y0) or (section, subsection)
            if table:
                columns, rows = tidy(table)
                units += _table_units(*where, f"Table: {where[1] or where[0]}", columns, rows, number, area, "ocr", 10)
                if any(ocr.UNREADABLE in cell for row in table for cell in row):
                    unread_pages.add(number)
            elif sum(map(len, lines)) > 20:
                for i in range(0, len(lines), 8):
                    units.append(Unit(*where, " ".join(lines[i:i + 8]), [], "ocr", False, [(number, pymupdf.Rect(area))]))
            else:
                continue
            ocr_pages.add(number)

    units = [u for u in units if u.text.strip()]
    if not units:
        raise UnreadablePdf("No text could be read from this PDF." + ("" if ocr.available() else
                            " It looks scanned, and reading scans is only available on macOS."))
    sizes = {p.number + 1: (p.rect.width, p.rect.height) for p in doc}
    for unit in units:
        if isinstance(reader, _KlhReader):
            for fix in sidecar["inline_symbols"]:
                if fix["replace"] not in unit.text:
                    unit.text = unit.text.replace(fix["find"], fix["replace"])
        unit.section = unit.section or "Document"
        unit.segments = _segments(unit.rects, sizes)
    return Extraction(units, len(doc), _printed_offset(doc), sorted(ocr_pages), sorted(unread_pages))


class _Reader:
    """Keeps the current heading while the pages are read in order."""

    def __init__(self):
        self.section = self.subsection = ""
        self.prev = None
        self._places: list[tuple[int, float, str, str]] = []

    def _heading(self, page: int, y: float, section: str, subsection: str) -> None:
        self.section, self.subsection, self.prev = section, subsection, None
        self._places.append((page, y, section, subsection))

    def heading_at(self, page: int, y: float) -> tuple[str, str] | None:
        """The heading above this position, for tables that sit between two headings."""
        above = [p for p in self._places if p[:2] <= (page, y + 5)]
        return above[-1][2:] if above else None


class _KlhReader(_Reader):
    def read(self, page: pymupdf.Page, skip: list[pymupdf.Rect], units: list[Unit]) -> None:
        for line in _page_lines(page, skip):
            if line.heading:
                self._heading(line.page, line.rect.y0, line.text, "")
                continue
            if line.all_bold and line.text.endswith(":") and not line.bullet \
                    and line.rect.x0 < LEFT_MARGIN and not line.text.startswith(("Penalty", "Clause")):
                self._heading(line.page, line.rect.y0, self.section, line.text.rstrip(":"))
                continue
            if _starts_unit(line, self.prev, self.section) or not units:
                units.append(Unit(self.section, self.subsection, line.text, [],
                                  standalone=self.section in ("FAQs", "Terminology", "Malpractice penalty policy")))
            else:
                units[-1].text += ("" if units[-1].text.endswith("-") else " ") + line.text
            units[-1].rects.append((line.page, line.rect))
            self.prev = line


class _GenericReader(_Reader):
    def __init__(self, doc: pymupdf.Document):
        super().__init__()
        self._doc_lines = [generic.read_lines(p, []) for p in doc]
        heights = [p.rect.height for p in doc]
        self._doc_lines = generic.drop_running_text(self._doc_lines, heights)
        self._finder = generic.HeadingFinder(self._doc_lines)
        self._last_heading = None

    def read(self, page: pymupdf.Page, skip: list[pymupdf.Rect], units: list[Unit]) -> None:
        for line in self._doc_lines[page.number]:
            middle = (line.rect.tl + line.rect.br) / 2
            if any(middle in area for area in skip):
                continue
            if level := self._finder.level(line):
                before = self._last_heading
                wraps = before and self.prev is None and before[0] == level and before[1].page == line.page \
                    and before[1].size == line.size and 0 <= line.rect.y0 - before[1].rect.y1 < 0.5 * line.rect.height \
                    and not generic.NUMBERED_HEADING.match(line.text)
                text = line.text.rstrip(":")
                if level == 1:
                    self._heading(line.page, line.rect.y0, f"{self.section} {text}" if wraps else text, "")
                else:
                    self._heading(line.page, line.rect.y0, self.section or text, f"{self.subsection} {text}" if wraps else text)
                self._last_heading = (level, line)
                continue
            if self.prev is None or generic.starts_unit(line, self.prev) or not units:
                units.append(Unit(self.section, self.subsection, line.text, []))
            else:
                units[-1].text += ("" if units[-1].text.endswith("-") else " ") + line.text
            units[-1].rects.append((line.page, line.rect))
            self.prev = line
