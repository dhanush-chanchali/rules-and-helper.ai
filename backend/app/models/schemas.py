"""Data structures shared by the pipeline and the API."""
from pydantic import BaseModel, Field


class Segment(BaseModel):
    """Part of a chunk on one page, with its box as fractions of the page."""
    page: int
    bbox: tuple[float, float, float, float]


class Chunk(BaseModel):
    id: str
    section: str
    subsection: str = ""
    content_type: str = "paragraph"
    text: str
    segments: list[Segment]
    order: int

    @property
    def pages(self) -> list[int]:
        return sorted({s.page for s in self.segments})

    @property
    def heading(self) -> str:
        return f"{self.section} > {self.subsection}" if self.subsection else self.section

    @property
    def search_text(self) -> str:
        return f"{self.heading}\n{self.text}"


class Citation(BaseModel):
    marker: int
    chunk_id: str
    document: str
    document_id: str = "official"
    section: str
    subsection: str
    pdf_pages: list[int]
    printed_pages: list[int]
    content_type: str
    excerpt: str
    segments: list[Segment]


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    conversation_id: str | None = Field(default=None, max_length=64)
    document_id: str = Field(default="official", max_length=64)


class SummaryPart(BaseModel):
    title: str
    pages: list[int]
    text: str


class Summary(BaseModel):
    overview: str
    questions: list[str]
    parts: list[SummaryPart]
    model: str


class RetrievedChunk(BaseModel):
    chunk_id: str
    heading: str
    pdf_pages: list[int]
    score: float | None


class ChatResponse(BaseModel):
    conversation_id: str
    question: str
    search_query: str
    answer: str
    answered: bool
    citations: list[Citation]
    warnings: list[str]
    retrieved: list[RetrievedChunk]
    model: str
    latency_ms: int
