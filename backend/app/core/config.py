"""All tunable settings. Override any of them in .env (see .env.example)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    # Source document
    pdf_path: Path = ROOT / "data/source/KLH_Document.pdf"
    tables_path: Path = ROOT / "data/source/image_tables.json"
    documents_dir: Path = ROOT / "data/documents"
    max_upload_mb: int = 50
    max_upload_pages: int = 300
    max_uploads: int = 20
    index_dir: Path = ROOT / "data/chroma_db"
    evaluation_dir: Path = ROOT / "evaluation"

    # Chunking. MiniLM only reads 256 tokens, so chunks stay below that.
    chunk_max_words: int = 150
    chunk_overlap_units: int = 1

    # Retrieval
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    candidates_per_retriever: int = 20
    top_k: int = 6
    max_context_chunks: int = 8
    # Cross-encoder logit below which nothing is considered relevant.
    min_relevance: float = -8.0

    # Generation: "ollama", "openai" (any compatible API) or "gemini"
    llm_provider: str = "ollama"
    llm_model: str = "qwen3:8b"
    llm_base_url: str = ""
    llm_api_key: str = ""
    # Ollama model that takes over when a cloud provider fails. Empty turns this off.
    llm_fallback_model: str = ""
    llm_timeout_seconds: float = 120
    llm_context_tokens: int = 8192

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
