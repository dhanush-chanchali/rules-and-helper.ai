"""The RAG flow: question -> retrieval -> LLM -> validated, cited answer."""
import logging
import time
import uuid
from collections import OrderedDict
from collections.abc import Iterator

from app.core.config import Settings
from app.generation import validation
from app.generation.prompts import ANSWER_HEADING, NOT_FOUND, answer_messages, condense_messages, unavailable_message
from app.generation.providers import Provider
from app.models.schemas import ChatResponse, Chunk, Citation, RetrievedChunk
from app.retrieval.retriever import Hit, Retriever

log = logging.getLogger(__name__)
HISTORY_TURNS = 3
MAX_CONVERSATIONS = 500


class Assistant:
    def __init__(self, retriever: Retriever, provider: Provider, settings: Settings,
                 document: str = "", document_id: str = "official", kind: str = "official"):
        self.retriever, self.provider, self.settings = retriever, provider, settings
        self.document, self.document_id, self.kind = document, document_id, kind
        self._history: OrderedDict[str, list[tuple[str, str]]] = OrderedDict()

    def ask(self, question: str, conversation_id: str | None = None) -> ChatResponse:
        for event, data in self.stream(question, conversation_id):
            if event == "final":
                return data
        raise RuntimeError("No answer produced")

    def stream(self, question: str, conversation_id: str | None = None) -> Iterator[tuple[str, object]]:
        """Yield ("status", str), ("token", str) and one ("final", ChatResponse)."""
        started = time.perf_counter()
        question = question.strip()
        conversation_id = conversation_id or uuid.uuid4().hex
        history = [t for t in self._history.get(conversation_id, []) if t[0] != question]

        yield "status", "Searching the document"
        query = self._standalone(self.retriever.speller.correct(question), history)
        hits = self.retriever.search(query)
        chunks = [h.chunk for h in hits]
        warnings: list[str] = []
        raw = NOT_FOUND
        if chunks:
            yield "status", f"Reading {len(chunks)} passages, starting with {chunks[0].section} (page {chunks[0].pages[0]})"
            messages = answer_messages(query, chunks, self.kind)
            raw = yield from self._generate(messages)
            text, cited, problems = self._validate(raw, query, chunks)
            if problems:
                log.info("Retrying answer: %s", problems)
                yield "status", "Checking the answer against its sources"
                retry = "".join(self.provider.stream(messages + [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": "Your answer has these problems: " + " ".join(problems) +
                     " Write the complete answer again in the same format, using only the passages."}]))
                text2, cited2, problems2 = self._validate(retry, query, chunks)
                if len(problems2) < len(problems):
                    raw, text, cited, problems = retry, text2, cited2, problems2
            warnings = problems

        answered = bool(chunks) and not validation.is_refusal(raw) and bool(cited)
        if not answered:
            text, cited, warnings = unavailable_message(self.kind), [], []
        response = ChatResponse(
            conversation_id=conversation_id, question=question, search_query=query, answer=text,
            answered=answered, citations=[self.citation(n, c, text) for n, c in enumerate(cited, 1)],
            warnings=warnings, retrieved=[_retrieved(h) for h in hits], model=self.provider.model,
            latency_ms=round((time.perf_counter() - started) * 1000))
        self._remember(conversation_id, history, question, text)
        yield "final", response

    def _generate(self, messages) -> Iterator[tuple[str, str]]:
        """Stream the visible answer, holding back the evidence step and any refusal."""
        text, released = "", False
        for token in self.provider.stream(messages):
            text += token
            if released:
                yield "token", token
            elif ANSWER_HEADING in text:
                released = True
                yield "token", validation.visible_part(text)
        return text

    @staticmethod
    def _validate(raw: str, question: str, chunks: list[Chunk]) -> tuple[str, list[Chunk], list[str]]:
        if validation.is_refusal(raw):
            return raw, [], []
        text = validation.attribute(validation.visible_part(raw), question, chunks, validation.evidence_markers(raw))
        text = validation.filter_conditions(text, chunks)
        text = validation.add_omitted_rules(text, raw, chunks)
        text, cited, invalid = validation.renumber(text, chunks)
        problems = []
        if not cited:
            problems.append("It has no valid passage citations.")
        elif numbers := validation.unsupported_numbers(text, question, cited):
            problems.append(f"These numbers are not in the cited passages: {', '.join(numbers)}.")
        problems += validation.false_grade_claims(text, chunks)
        if validation.lacks_amount(question, text):
            problems.append(f"The question asks how much money, and your answer gives no amount. If the passages do not state the amount, reply with exactly {NOT_FOUND}.")
        if invalid:
            problems.append("It cites passage numbers that were not provided.")
        return text, cited, problems

    def _standalone(self, question: str, history: list[tuple[str, str]]) -> str:
        if not history:
            return question
        rewritten = "".join(self.provider.stream(condense_messages(history[-HISTORY_TURNS:], question))).strip()
        return rewritten if 2 <= len(rewritten) <= 500 else question

    def _remember(self, conversation_id, history, question, answer) -> None:
        self._history[conversation_id] = (history + [(question, answer)])[-HISTORY_TURNS:]
        self._history.move_to_end(conversation_id)
        while len(self._history) > MAX_CONVERSATIONS:
            self._history.popitem(last=False)

    def citation(self, marker: int, c: Chunk, answer: str) -> Citation:
        return Citation(
            marker=marker, chunk_id=c.id, document=self.document, document_id=self.document_id, section=c.section,
            subsection=c.subsection, pdf_pages=c.pages, printed_pages=self.retriever.index.printed_pages(c.pages),
            content_type=c.content_type, excerpt=validation.best_excerpt(c, answer), segments=c.segments)


def _retrieved(hit: Hit) -> RetrievedChunk:
    return RetrievedChunk(chunk_id=hit.chunk.id, heading=hit.chunk.heading, pdf_pages=hit.chunk.pages,
                          score=None if hit.score is None else round(hit.score, 2))
