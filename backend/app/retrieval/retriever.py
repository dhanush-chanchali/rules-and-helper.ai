"""Hybrid retrieval: dense + BM25 -> rank fusion -> cross-encoder -> section expansion."""
import re
from collections import defaultdict
from dataclasses import dataclass

from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder

from app.core.config import Settings
from app.generation.prompts import LETTER_GRADE
from app.models.schemas import Chunk
from app.retrieval.index import DocumentIndex
from app.retrieval.spelling import Speller

RRF_K = 60
STOPWORDS = set("a an and are as at be by can do does for from get how i if in is it me my of on or "
                "the this to was what when which who will with you your".split())
# Sections made of unrelated entries: neighbours there add noise, not context.
LIST_SECTIONS = {"FAQs", "Terminology", "Course Categories"}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?\+?", text.lower())
    # Light stemming so "penalties" matches "penalty" and "exams" matches "exam".
    stems = [re.sub(r"ies$", "y", w) if len(w) > 4 else w for w in words if w not in STOPWORDS]
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in stems]


def split_question(question: str) -> list[str]:
    """The full question plus its parts, so each part of a compound question is searched."""
    parts = re.split(r"[?.!;]\s+|,\s*(?:and\s+)?|\s+and\s+(?=(?:how|what|when|who|does|do|is|will|can|for|from|in)\b)",
                     question)
    parts = [p.strip(" ?.") for p in parts]
    return [question] + [p for p in parts if len(tokenize(p)) >= 2 and p != question.strip(" ?.")][:4]


@dataclass
class Hit:
    chunk: Chunk
    score: float | None  # None when added as neighbouring context


class Retriever:
    def __init__(self, index: DocumentIndex, settings: Settings, reranker: CrossEncoder):
        self.index, self.settings = index, settings
        self.reranker = reranker
        self.refresh()

    def refresh(self) -> None:
        self._ids = list(self.index.chunks)
        self._bm25 = BM25Okapi([tokenize(self.index.chunks[i].search_text) for i in self._ids])
        self.speller = Speller([c.search_text for c in self.index.chunks.values()],
                               set(self.index.embedder.tokenizer.get_vocab()))

    def _bm25_search(self, query: str, limit: int) -> list[str]:
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: -scores[i])[:limit]
        return [self._ids[i] for i in ranked if scores[i] > 0]

    def _candidates(self, query: str) -> list[str]:
        limit = self.settings.candidates_per_retriever
        fused: dict[str, float] = defaultdict(float)
        for ranking in (self.index.dense_search(query, limit), self._bm25_search(query, limit)):
            for rank, chunk_id in enumerate(ranking):
                fused[chunk_id] += 1 / (RRF_K + rank)
        return sorted(fused, key=lambda c: -fused[c])[:limit]

    def search(self, question: str) -> list[Hit]:
        """Relevant chunks, best first. Empty when nothing clears the relevance threshold."""
        chunks = self.index.chunks
        rankings, best = [], defaultdict(lambda: float("-inf"))
        for query in split_question(question):
            ids = self._candidates(query)
            scores = self.reranker.predict([(query, chunks[i].search_text) for i in ids], activation_fn=_identity)
            ranked = sorted(zip(ids, map(float, scores)), key=lambda x: -x[1])
            rankings.append([i for i, s in ranked if s >= self.settings.min_relevance])
            for i, s in ranked:
                best[i] = max(best[i], s)

        # Take turns between the question's parts so no part is crowded out.
        chosen: list[str] = []
        limit = max(self.settings.top_k, 2 * len(rankings))
        for rank in range(limit):
            for ranking in rankings:
                if rank < len(ranking) and ranking[rank] not in chosen and len(chosen) < limit:
                    chosen.append(ranking[rank])
        if chosen and LETTER_GRADE.search(question):  # needed to tell which grade is lower
            scale = [i for i in self._candidates("absolute grading letter grade point percentage table")
                     if chunks[i].content_type == "table"][:1]
            chosen += [i for i in scale if i not in chosen]
        hits = [Hit(chunks[i], best[i] if i in best else None) for i in chosen]
        return self._expand(hits)

    def _expand(self, hits: list[Hit]) -> list[Hit]:
        """Add the rest of a matched section: rules and their exceptions often sit side by side."""
        seen = {h.chunk.id for h in hits}
        room = self.settings.max_context_chunks - len(hits)
        for hit in list(hits[:4]):
            c = hit.chunk
            if c.section in LIST_SECTIONS:
                continue
            siblings = [o for o in self.index.chunks.values()
                        if o.section == c.section and o.subsection == c.subsection and abs(o.order - c.order) <= 2]
            for sibling in siblings:
                if room > 0 and sibling.id not in seen:
                    hits.append(Hit(sibling, None))
                    seen.add(sibling.id)
                    room -= 1
        return hits


def _identity(x):
    return x
