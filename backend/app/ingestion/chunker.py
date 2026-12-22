"""Packs neighbouring units of one subsection into chunks; never crosses a section."""
from app.ingestion.extract import Unit
from app.models.schemas import Chunk, Segment


def _merge(segments: list[Segment]) -> list[Segment]:
    pages: dict[int, tuple] = {}
    for s in segments:
        a = pages.get(s.page)
        b = s.bbox
        pages[s.page] = b if a is None else (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
    return [Segment(page=p, bbox=b) for p, b in sorted(pages.items())]


def build_chunks(units: list[Unit], max_words: int, overlap_units: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    current: list[Unit] = []

    def flush() -> None:
        if current:
            chunks.append(Chunk(
                id=f"c{len(chunks):03d}", order=len(chunks),
                section=current[0].section, subsection=current[0].subsection,
                content_type=current[0].content_type,
                text="\n".join(u.text for u in current),
                segments=_merge([s for u in current for s in u.segments])))

    for unit in units:
        if current:
            last = current[-1]
            same_topic = (last.section, last.subsection) == (unit.section, unit.subsection)
            same_page = last.segments[-1].page == unit.segments[0].page
            words = sum(len(u.text.split()) for u in current) + len(unit.text.split())
            if unit.standalone or last.standalone or not same_topic or not same_page:
                flush()
                current = []
            elif words > max_words:
                flush()
                tail = current[-overlap_units:] if overlap_units else []
                fits = sum(len(u.text.split()) for u in tail) + len(unit.text.split()) <= max_words
                current = tail if fits else []
        current.append(unit)
    flush()
    return chunks
