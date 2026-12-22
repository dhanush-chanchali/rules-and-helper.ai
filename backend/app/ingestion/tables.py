"""Turning table rows into searchable text."""
import re


def clean(text: str | None) -> str:
    text = (text or "").replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def table_text(title: str, columns: list[str], rows: list[list[str]]) -> str:
    """One self-contained line per row, so values never lose their headers."""
    body = []
    for row in rows:
        cells = [f"{c}: {clean(v)}" if c else clean(v) for c, v in zip(columns, row) if clean(v)]
        body.append(" | ".join(cells))
    return "\n".join([title, *filter(None, body)])


def tidy(rows: list[list[str | None]]) -> tuple[list[str], list[list[str]]]:
    """Split raw rows into headers and data: drops empty columns and joins split header rows."""
    grid = [[clean(v) for v in row] for row in rows]
    grid = [row for row in grid if any(row)]
    if not grid:
        return [], []
    keep = [i for i in range(len(grid[0])) if any(row[i] for row in grid)]
    grid = [[row[i] for i in keep] for row in grid]
    header, data = grid[0], grid[1:]
    if data and sum(bool(v) for v in header) <= len(header) / 2:  # first row is only a spanning title
        header, data = [clean(f"{a} {b}") for a, b in zip(header, data[0])], data[1:]
    return header, data
