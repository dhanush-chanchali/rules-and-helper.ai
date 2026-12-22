"""REST API. Interactive docs are served at /docs."""
import json
import logging
from functools import lru_cache
from typing import Literal

import pymupdf
from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app.core.services import Services
from app.generation.providers import ProviderError
from app.ingestion.extract import UnreadablePdf
from app.generation.summary import summarise
from app.models.schemas import ChatRequest, ChatResponse, Citation, Summary
from app.retrieval.attendance import attendance_limits
from app.retrieval.highlight import example_rules
from app.retrieval.library import OFFICIAL, Document

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def services(request: Request) -> Services:
    return request.app.state.services


class EvaluateRequest(BaseModel):
    scope: Literal["official", "all"] = "official"


def _find(request: Request, doc_id: str) -> Document:
    document = services(request).library.documents.get(doc_id)
    if document is None:
        raise HTTPException(404, "This document is no longer available. Choose another one.")
    return document


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request):
    assistant = _find(request, body.document_id).assistant
    try:
        return assistant.ask(body.question, body.conversation_id)
    except ProviderError as e:
        raise HTTPException(503, str(e)) from e


@router.post("/chat/stream")
def chat_stream(body: ChatRequest, request: Request):
    """Server-sent events: status, token, final, error."""
    assistant = _find(request, body.document_id).assistant

    def events():
        try:
            for event, data in assistant.stream(body.question, body.conversation_id):
                payload = data.model_dump() if isinstance(data, ChatResponse) else data
                yield f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        except ProviderError as e:
            yield f"event: error\ndata: {json.dumps(str(e))}\n\n"
        except Exception:
            log.exception("Chat failed")
            yield f"event: error\ndata: {json.dumps('Something went wrong while answering. Please try again.')}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.post("/ingest")
def ingest(request: Request, force: bool = False):
    """Re-index the official PDF. Does nothing if it is unchanged, unless forced."""
    document = services(request).library.official
    rebuilt = document.index.ensure(force=force)
    if rebuilt:
        document.retriever.refresh()
    return {"rebuilt": rebuilt, **_describe(document)}


def _describe(d: Document) -> dict:
    m = d.index.manifest
    return {"id": d.id, "document": d.name, "official": d.id == OFFICIAL, "kind": d.kind, "skipped_images": d.skipped_images, "indexed": bool(m),
            "pages": m["pages"], "chunks": m["chunks"], "sections": m["sections"], "table_chunks": m["tables"],
            "printed_offset": m["printed_offset"], "ocr_pages": m["ocr_pages"], "unread_pages": m["unread_pages"],
            "sha256": m["fingerprint"]["pdf_sha256"], "embedding_model": m["fingerprint"]["embedding_model"],
            "reranker_model": d.index.settings.reranker_model}


Kind = Literal["rules", "study"]


@router.get("/documents")
def documents(request: Request, kind: Kind = "rules"):
    """Rules documents (the official one first), or study material."""
    return [_describe(d) for d in list(services(request).library.documents.values())
            if (d.kind == "study") == (kind == "study")]


@router.post("/documents", status_code=201)
async def upload_document(request: Request, name: str = Query(min_length=1, max_length=200),
                          kind: Kind = "rules"):
    """Upload a file as the raw request body: a PDF, or for study material also .docx. Returns once it is indexed and ready for questions."""
    s = services(request)
    limit, data = s.settings.max_upload_mb * 1024 * 1024, bytearray()
    async for part in request.stream():
        data += part
        if len(data) > limit:
            raise HTTPException(413, f"This file is larger than {s.settings.max_upload_mb} MB.")
    try:
        return _describe(await run_in_threadpool(s.library.add, bytes(data), name, kind))
    except UnreadablePdf as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:
        log.exception("Upload failed")
        raise HTTPException(500, "This file could not be processed.") from e


@router.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: str, request: Request):
    if doc_id == OFFICIAL:
        raise HTTPException(403, "The official document cannot be removed.")
    _find(request, doc_id)
    services(request).library.remove(doc_id)


@router.get("/documents/{doc_id}/summary", response_model=Summary | None)
def saved_summary(doc_id: str, request: Request):
    _find(request, doc_id)
    return services(request).library.saved_summary(doc_id)


@router.post("/documents/{doc_id}/summary")
def create_summary(doc_id: str, request: Request):
    """Server-sent events: part, token, part_done, overview, final, error."""
    document, s = _find(request, doc_id), services(request)
    if document.kind != "study":
        raise HTTPException(400, "Summaries are for study material. Upload the file under Academic help.")

    def events():
        try:
            for event, data in summarise(list(document.index.chunks.values()), s.provider):
                if event == "final":
                    s.library.save_summary(doc_id, Summary(**data))
                yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        except ProviderError as e:
            yield f"event: error\ndata: {json.dumps(str(e))}\n\n"
        except Exception:
            log.exception("Summary failed")
            yield f"event: error\ndata: {json.dumps('The summary could not be finished. Please try again.')}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.get("/document/status")
def document_status(request: Request, doc: str = OFFICIAL):
    return _describe(_find(request, doc))


@router.get("/document/sections")
def document_sections(request: Request, doc: str = OFFICIAL):
    sections: dict[str, dict] = {}
    for c in _find(request, doc).index.chunks.values():
        entry = sections.setdefault(c.section, {"section": c.section, "first_page": c.pages[0], "chunks": 0})
        entry["chunks"] += 1
    return list(sections.values())


@router.get("/document/pages/{page}")
def document_page(page: int, request: Request, doc: str = OFFICIAL):
    index = _find(request, doc).index
    if not 1 <= page <= index.manifest["pages"]:
        raise HTTPException(404, "Page not found")
    return {"page": page, "printed_page": next(iter(index.printed_pages([page])), None),
            "chunks": [c for c in index.chunks.values() if page in c.pages]}


@router.get("/document/highlights", response_model=list[Citation])
def document_highlights(request: Request, doc: str = OFFICIAL):
    """Example rules and their places in the document."""
    document = _find(request, doc)
    rules = example_rules(list(document.index.chunks.values()))
    return [document.assistant.citation(n, chunk, line).model_copy(update={"excerpt": line})
            for n, (chunk, line) in enumerate(rules, 1)]


@router.get("/document/attendance")
def document_attendance(request: Request, doc: str = OFFICIAL):
    """The attendance limits and class weights stated in the document, with their sources, for the calculator."""
    document = _find(request, doc)
    limits = attendance_limits(list(document.index.chunks.values()))
    if limits is None:
        raise HTTPException(404, "This document does not state a minimum attendance.")
    return {name: found and {"value": found[0], "source": document.assistant.citation(1, found[1], found[1].text)}
            for name, found in limits.items()}


@lru_cache(maxsize=40)
def _render(path: str, page: int) -> bytes:
    with pymupdf.open(path) as pdf:
        return pdf[page - 1].get_pixmap(dpi=140).tobytes("png")


@router.get("/document/pages/{page}/image")
def document_page_image(page: int, request: Request, doc: str = OFFICIAL):
    index = _find(request, doc).index
    if not 1 <= page <= index.manifest["pages"]:
        raise HTTPException(404, "Page not found")
    return Response(_render(str(index.pdf_path), page), media_type="image/png",
                    headers={"Cache-Control": "max-age=3600"})


@router.get("/document/file")
def document_file(request: Request, doc: str = OFFICIAL):
    found = _find(request, doc)
    return FileResponse(found.index.pdf_path, media_type="application/pdf",
                        filename=found.name if found.name.lower().endswith(".pdf") else f"{found.name}.pdf",
                        content_disposition_type="inline")


@router.get("/health")
def health(request: Request):
    s = services(request)
    problem = s.provider.check()
    return {"status": "degraded" if problem else "ok", "index_ready": bool(s.library.official.index.manifest),
            "llm": {"provider": s.provider.name, "model": s.provider.model, "ready": problem is None, "problem": problem}}


@router.post("/evaluate", status_code=202)
def evaluate(body: EvaluateRequest, request: Request):
    """Run the benchmark against the live pipeline. Poll /evaluate/results for progress."""
    s = services(request)
    if problem := s.provider.check():
        raise HTTPException(503, problem)
    if not s.evaluator.start(body.scope):
        raise HTTPException(409, "An evaluation is already running")
    return s.evaluator.state()


@router.get("/evaluate/results")
def evaluation_results(request: Request):
    return services(request).evaluator.state()
