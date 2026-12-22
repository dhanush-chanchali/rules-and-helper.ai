import json

import pytest

from app.core.config import get_settings
from app.ingestion.chunker import build_chunks
from app.ingestion.extract import extract


@pytest.fixture(scope="session")
def settings():
    return get_settings()


@pytest.fixture(scope="session")
def chunks(settings):
    units = extract(settings.pdf_path, settings.tables_path).units
    return build_chunks(units, settings.chunk_max_words, settings.chunk_overlap_units)


@pytest.fixture(scope="session")
def sidecar(settings):
    return json.loads(settings.tables_path.read_text(encoding="utf-8"))
