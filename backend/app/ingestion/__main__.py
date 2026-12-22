"""python -m app.ingestion [--force] -> builds the indexes, and downloads the retrieval models on first use."""
import sys

from app.core.config import get_settings
from app.generation.providers import create_provider
from app.retrieval.library import Library

settings = get_settings()
index = Library(settings, create_provider(settings)).official.index
if "--force" in sys.argv:
    index.ensure(force=True)
print("Index ready", {k: v for k, v in index.manifest.items() if k != "fingerprint"})
