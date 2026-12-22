"""Picks example rules from a document's own text, for the page stack on the Ask page."""
import re

from app.models.schemas import Chunk
from app.retrieval.attendance import MINIMUM

RULE = re.compile(r"\b(?:must|required|requires?|minimum|maximum|up to|at least|eligible|greater than|limit|fine)\b", re.I)


def _is_rule(line: str) -> bool:
    """A short, complete sentence that states a requirement with a number."""
    return (8 <= len(line.split()) <= 32 and line[0].isupper() and line.endswith(".")
            and bool(re.search(r"\d", line) and RULE.search(line)))


def example_rules(chunks: list[Chunk], limit: int = 6) -> list[tuple[Chunk, str]]:
    """Up to `limit` passages on different pages and in different sections, with the line that states each rule.

    The minimum attendance rule comes first when there is one; the others are spread over the document.
    """
    ordered = [c for c in sorted(chunks, key=lambda c: c.order) if c.content_type == "paragraph"]
    first = next(((c, line) for c in ordered for line in c.text.split("\n") if MINIMUM[0].search(line)), None)
    pages = set(first[0].pages) if first else set()
    sections = {first[0].section} if first else set()
    others = []
    for chunk in ordered:
        line = next((x for x in chunk.text.split("\n") if _is_rule(x)), None)
        if line and len(chunk.pages) == 1 and chunk.pages[0] not in pages and chunk.section not in sections:
            others.append((chunk, line))
            pages.add(chunk.pages[0])
            sections.add(chunk.section)
    wanted = limit - bool(first)
    if len(others) > wanted:
        others = [others[i * len(others) // wanted] for i in range(wanted)]
    return ([first] if first else []) + others
