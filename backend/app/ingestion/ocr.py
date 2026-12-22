"""Reads tables and text that a PDF stores as pictures.

Uses the text recognition built into macOS. On other systems `available()` is False,
and the caller reports the affected pages instead of silently losing them.
"""
import io
import re
from collections import Counter

import numpy as np
import pymupdf

DPI = 300
UNREADABLE = "[unreadable]"


def available() -> bool:
    try:
        import ocrmac.ocrmac  # noqa: F401
        return True
    except ImportError:
        return False


def _recognise(image) -> list[tuple[str, float, float, float, float]]:
    """(text, x0, y0, x1, y1) in pixels, origin at the top left."""
    from ocrmac import ocrmac
    w, h = image.size
    found = ocrmac.OCR(image, recognition_level="accurate", language_preference=["en-US"]).recognize()
    return [(t, b[0] * w, (1 - b[1] - b[3]) * h, (b[0] + b[2]) * w, (1 - b[1]) * h) for t, _, b in found]


def _render(page: pymupdf.Page, area: pymupdf.Rect):
    from PIL import Image
    return Image.open(io.BytesIO(page.get_pixmap(clip=area, dpi=DPI).tobytes("png"))).convert("L")


def _lines(dark: np.ndarray, axis: int) -> list[int]:
    """Centres of ruled lines: rows (axis=1) or columns (axis=0) that are almost fully dark."""
    hits = np.flatnonzero(dark.mean(axis=axis) > 0.75)
    if not len(hits):
        return []
    groups = np.split(hits, np.flatnonzero(np.diff(hits) > 5) + 1)
    return [int(g.mean()) for g in groups]


def _read_cell(cell) -> str:
    """Recognition skips lone characters, so show it the cell several times in a row."""
    from PIL import Image
    ink = np.asarray(cell) < 140
    if ink.mean() < 0.0005:
        return ""
    ys, xs = np.nonzero(ink)
    crop = cell.crop((max(xs.min() - 4, 0), max(ys.min() - 4, 0), xs.max() + 5, ys.max() + 5))
    gap = max(crop.height // 2, 14)
    strip = Image.new("L", ((crop.width + gap) * 5 + gap, crop.height + 2 * gap), 255)
    for i in range(5):
        strip.paste(crop, (gap + i * (crop.width + gap), gap))
    words = " ".join(t for t, *_ in _recognise(strip)).split()
    if not words:
        return UNREADABLE
    word = Counter(words).most_common(1)[0][0]
    size = len(word) // 5
    return word[:size] if size and word == word[:size] * 5 else word  # copies read as one word


def _settle_zero_or_o(table: list[list[str]]) -> None:
    """A lone 0 or O looks the same; the rest of the column tells which it is."""
    for column in range(len(table[0])):
        others = [r[column] for r in table[1:] if r[column] not in ("0", "O", "o", "", UNREADABLE)]
        if not others:
            continue
        digits = sum(any(ch.isdigit() for ch in v) for v in others) > len(others) / 2
        for row in table[1:]:
            if row[column] in ("0", "O", "o"):
                row[column] = "0" if digits else "O"


def read_area(page: pymupdf.Page, area: pymupdf.Rect) -> tuple[list[list[str]] | None, list[str]]:
    """Return (table rows, []) for a ruled table, otherwise (None, text lines)."""
    image = _render(page, area)
    words = _recognise(image)
    dark = np.asarray(image) < 140
    rows, columns = _lines(dark, 1), _lines(dark, 0)
    if len(rows) >= 3 and len(columns) >= 3:
        table = []
        for top, bottom in zip(rows, rows[1:]):
            line = []
            for left, right in zip(columns, columns[1:]):
                inside = [w for w in words if left < (w[1] + w[3]) / 2 < right and top < (w[2] + w[4]) / 2 < bottom]
                inside.sort(key=lambda w: (round(w[2] / 25), w[1]))
                text = " ".join(w[0] for w in inside)
                line.append(text or _read_cell(image.crop((left + 5, top + 5, right - 4, bottom - 4))))
            table.append(line)
        _settle_zero_or_o(table)
        return table, []
    lines: list[list] = []
    for w in sorted(words, key=lambda w: (w[2] + w[4]) / 2):
        middle = (w[2] + w[4]) / 2
        if lines and abs(lines[-1][0] - middle) < (w[4] - w[2]) / 2:
            lines[-1][1].append(w)
        else:
            lines.append([middle, [w]])
    return None, [re.sub(r"\s+", " ", " ".join(w[0] for w in sorted(ws, key=lambda w: w[1]))) for _, ws in lines]
