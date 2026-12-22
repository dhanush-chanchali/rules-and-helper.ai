"""Persistent index: ChromaDB for vectors, chunks.json for BM25 and citations."""
import hashlib
import json
import logging
import threading
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from app.core.config import Settings
from app.ingestion.chunker import build_chunks
from app.ingestion.extract import extract
from app.models.schemas import Chunk

log = logging.getLogger(__name__)
PIPELINE_VERSION = 3  # bump when extraction or chunking logic changes


def file_hash(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DocumentIndex:
    def __init__(self, settings: Settings, embedder: SentenceTransformer, client: chromadb.ClientAPI,
                 pdf_path: Path, folder: Path, collection: str):
        self.settings, self.embedder, self.client = settings, embedder, client
        self.pdf_path, self.folder, self.collection_name = pdf_path, folder, collection
        self._lock = threading.Lock()
        self.chunks: dict[str, Chunk] = {}
        self.manifest: dict = {}

    @property
    def _manifest_path(self):
        return self.folder / "manifest.json"

    @property
    def _chunks_path(self):
        return self.folder / "chunks.json"

    def _fingerprint(self) -> dict:
        s = self.settings
        return {
            "pdf_sha256": file_hash(self.pdf_path), "tables_sha256": file_hash(s.tables_path),
            "embedding_model": s.embedding_model, "chunk_max_words": s.chunk_max_words,
            "chunk_overlap_units": s.chunk_overlap_units, "pipeline_version": PIPELINE_VERSION,
        }

    def ensure(self, force: bool = False) -> bool:
        """Load the index, rebuilding only if the document or settings changed."""
        with self._lock:
            fingerprint = self._fingerprint()
            if not force and self._manifest_path.exists() and self._chunks_path.exists():
                manifest = json.loads(self._manifest_path.read_text())
                if manifest["fingerprint"] == fingerprint:
                    items = json.loads(self._chunks_path.read_text())
                    self.chunks = {c["id"]: Chunk(**c) for c in items}
                    self.collection = self.client.get_collection(self.collection_name)
                    if self.collection.count() == len(self.chunks):
                        self.manifest = manifest
                        return False
            self._build(fingerprint)
            return True

    def _build(self, fingerprint: dict) -> None:
        s = self.settings
        extraction = extract(self.pdf_path, s.tables_path)
        chunks = build_chunks(extraction.units, s.chunk_max_words, s.chunk_overlap_units)
        vectors = self.embedder.encode([c.search_text for c in chunks], normalize_embeddings=True)

        self.drop()
        self.collection = self.client.create_collection(self.collection_name, metadata={"hnsw:space": "cosine"})
        self.collection.add(
            ids=[c.id for c in chunks], embeddings=vectors.tolist(), documents=[c.text for c in chunks],
            metadatas=[{"section": c.section, "subsection": c.subsection, "page": c.pages[0],
                        "content_type": c.content_type} for c in chunks])
        self.chunks = {c.id: c for c in chunks}
        self.manifest = {
            "fingerprint": fingerprint, "chunks": len(chunks),
            "pages": extraction.page_count,
            "printed_offset": extraction.printed_offset, "ocr_pages": extraction.ocr_pages,
            "unread_pages": extraction.unread_pages,
            "sections": len({c.section for c in chunks}),
            "tables": sum(c.content_type in ("table", "ocr") for c in chunks),
        }
        self._chunks_path.write_text(json.dumps([c.model_dump() for c in chunks], ensure_ascii=False))
        self._manifest_path.write_text(json.dumps(self.manifest, indent=2))
        log.info("Indexed %d chunks", len(chunks))

    def drop(self) -> None:
        if self.collection_name in [c.name for c in self.client.list_collections()]:
            self.client.delete_collection(self.collection_name)

    def printed_pages(self, pages: list[int]) -> list[int]:
        """Page numbers as printed on the paper; empty when the document does not show them."""
        offset = self.manifest.get("printed_offset")
        return [] if offset is None else [p + offset for p in pages]

    def dense_search(self, query: str, limit: int) -> list[str]:
        vector = self.embedder.encode([query], normalize_embeddings=True).tolist()
        return self.collection.query(query_embeddings=vector, n_results=limit, include=[])["ids"][0]
