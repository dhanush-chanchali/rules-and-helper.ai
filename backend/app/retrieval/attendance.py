"""Finds the attendance limits and class weights in a document's own text, for the calculator. No value is written in the code."""
import re

from app.models.schemas import Chunk

MINIMUM = (re.compile(r"minimum attendance\b[^.%]{0,40}?(\d{1,2})\s?%", re.I),
           re.compile(r"(\d{1,2})\s?% attendance is (?:required|mandatory|compulsory)", re.I))
CONDONATION = (re.compile(r"up ?to (\d{1,2})\s?% condonation", re.I),
               re.compile(r"condonation[^.%]{0,60}?up ?to (\d{1,2})\s?%", re.I))

CREDITS = re.compile(r"every\s+([^.]*?)\s+hours?\s+equals?\s+(\d*\.?\d+)\s+credits?", re.I)
# The three kinds of class that KLH counts, and the word that names each one in the document.
COMPONENTS = {"Lecture": "lecture", "Practical": "practical", "Skilling": "skill"}


def _first(chunks: list[Chunk], patterns) -> tuple[int, Chunk] | None:
    for pattern in patterns:
        for chunk in chunks:
            if found := pattern.search(chunk.text):
                return int(found[1]), chunk
    return None


def _weights(chunks: list[Chunk]) -> tuple[dict[str, int], Chunk] | None:
    """Credits per hour of each kind of class, times 100 so that the arithmetic stays in whole numbers."""
    for chunk in chunks:
        weights = {name: round(float(credits) * 100) for kinds, credits in CREDITS.findall(chunk.text)
                   for name, word in COMPONENTS.items() if word in kinds.lower()}
        if len(weights) == len(COMPONENTS) and all(weights.values()):
            return {name: weights[name] for name in COMPONENTS if name in weights}, chunk
    return None


def attendance_limits(chunks: list[Chunk]) -> dict | None:
    """Minimum percentage, largest condonation and class weights, each with the passage that states it."""
    ordered = sorted(chunks, key=lambda c: c.order)
    minimum = _first(ordered, MINIMUM)
    if not minimum or not 0 < minimum[0] < 100:
        return None
    return {"minimum": minimum, "condonation": _first(ordered, CONDONATION), "weights": _weights(ordered)}
