"""The official rules, uploaded rules and uploaded study material. Each document has its own index and assistant."""
import hashlib
import json
import logging
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

import chromadb
import pymupdf
from sentence_transformers import CrossEncoder, SentenceTransformer

from app.core.config import Settings
from app.generation.assistant import Assistant
from app.generation.providers import Provider
from app.ingestion.extract import UnreadablePdf
from app.ingestion.word import word_to_pdf
from app.models.schemas import Summary
from app.retrieval.index import DocumentIndex
from app.retrieval.retriever import Retriever

log = logging.getLogger(__name__)
OFFICIAL = "official"


@dataclass
class Document:
    id: str
    name: str
    kind: str  # "official", "rules" or "study"
    skipped_images: int  # pictures left out of a Word file
    index: DocumentIndex
    retriever: Retriever
    assistant: Assistant


class Library:
    def __init__(self, settings: Settings, provider: Provider):
        self.settings, self.provider = settings, provider
        self._embedder = SentenceTransformer(settings.embedding_model)
        self._reranker = CrossEncoder(settings.reranker_model)
        settings.index_dir.mkdir(parents=True, exist_ok=True)
        settings.documents_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(settings.index_dir), settings=chromadb.Settings(anonymized_telemetry=False))
        self._lock = threading.Lock()
        self.documents: dict[str, Document] = {
            OFFICIAL: self._open(OFFICIAL, {"name": settings.pdf_path.name, "kind": OFFICIAL}, settings.pdf_path, settings.index_dir)}
        for folder in sorted(settings.documents_dir.iterdir(), key=lambda p: p.stat().st_mtime):
            info = folder / "info.json"
            if not info.exists():
                continue
            try:
                details = json.loads(info.read_text(encoding="utf-8"))
                self.documents[folder.name] = self._open(folder.name, details, folder / "document.pdf", folder)
            except Exception:  # one damaged upload must not stop the portal
                log.exception("Skipping uploaded document %s", folder.name)

    @property
    def official(self) -> Document:
        return self.documents[OFFICIAL]

    def _open(self, doc_id: str, info: dict, pdf: Path, folder: Path) -> Document:
        index = DocumentIndex(self.settings, self._embedder, self._client, pdf, folder, f"doc_{doc_id}")
        index.ensure()
        retriever = Retriever(index, self.settings, self._reranker)
        name, kind = info["name"], info.get("kind", "rules")
        assistant = Assistant(retriever, self.provider, self.settings, name, doc_id, kind)
        return Document(doc_id, name, kind, info.get("skipped_images", 0), index, retriever, assistant)

    def add(self, data: bytes, name: str, kind: str = "rules") -> Document:
        """Index an uploaded file. The same file uploaded twice is only stored once.

        Rules must be PDFs, because answers cite their pages. Study material may also be a Word file.
        """
        digest = hashlib.sha256(data).hexdigest()
        info = {"name": name, "kind": kind}
        if kind == "study" and data[:4] == b"PK\x03\x04":
            data, info["skipped_images"] = word_to_pdf(data)
        elif kind == "study" and data[:4] == b"\xd0\xcf\x11\xe0":
            raise UnreadablePdf("This is an old Word file (.doc). Save it as .docx or PDF, then upload it again.")
        elif b"%PDF" not in data[:1024]:
            raise UnreadablePdf("This file is not a PDF or Word document." if kind == "study" else "This file is not a PDF.")
        with self._lock:
            temporary = self.settings.documents_dir / "incoming.pdf"
            temporary.write_bytes(data)
            try:
                if kind == "rules" and digest == self.official.index.manifest["fingerprint"]["pdf_sha256"]:
                    return self.official
                doc_id = digest[:16] if kind == "rules" else f"s{digest[:15]}"
                if doc_id in self.documents:
                    return self.documents[doc_id]
                if sum(d.kind == kind for d in self.documents.values()) >= self.settings.max_uploads:
                    raise UnreadablePdf("The document library is full. Remove an uploaded document first.")
                self._check_length(temporary)
                folder = self.settings.documents_dir / doc_id
                folder.mkdir(exist_ok=True)
                temporary.replace(folder / "document.pdf")
                try:
                    document = self._open(doc_id, info, folder / "document.pdf", folder)
                except Exception:
                    shutil.rmtree(folder, ignore_errors=True)
                    raise
                (folder / "info.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
                self.documents[doc_id] = document
                return document
            finally:
                temporary.unlink(missing_ok=True)

    def _check_length(self, path: Path) -> None:
        try:
            with pymupdf.open(path) as doc:
                pages = len(doc)
        except Exception as e:
            raise UnreadablePdf("This file could not be opened as a PDF.") from e
        if pages > self.settings.max_upload_pages:
            raise UnreadablePdf(f"This PDF has {pages} pages; the limit is {self.settings.max_upload_pages}.")

    def saved_summary(self, doc_id: str) -> Summary | None:
        path = self.settings.documents_dir / doc_id / "summary.json"
        return Summary.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else None

    def save_summary(self, doc_id: str, summary: Summary) -> None:
        folder = self.settings.documents_dir / doc_id
        if folder.exists():  # it may have been removed while the summary was written
            (folder / "summary.json").write_text(summary.model_dump_json(), encoding="utf-8")

    def remove(self, doc_id: str) -> None:
        with self._lock:
            document = self.documents.pop(doc_id)
            document.index.drop()
            shutil.rmtree(self.settings.documents_dir / doc_id, ignore_errors=True)
