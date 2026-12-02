"""Shared test setup.

Everything here runs BEFORE any `app` module is imported, so:
  * the database is a throwaway file, never your real memoai.db
  * the sentence-transformers model is replaced by a tiny fake (no download)
  * a dummy GROQ_API_KEY exists, because app.services.speech_to_text builds a
    Groq client at import time and fails without one
"""
import os
import sys
import tempfile
import types
import zlib
from pathlib import Path

import numpy as np
import pytest

_TEST_DB_DIR = tempfile.mkdtemp(prefix="memoai-tests-")
os.environ["MEMOAI_DB_PATH"] = str(Path(_TEST_DB_DIR) / "test.db")
os.environ.setdefault("GROQ_API_KEY", "test-key")

EMBED_DIM = 8


def _vector(text: str) -> np.ndarray:
    """Deterministic fake embedding: the same text always gives the same vector."""
    rng = np.random.default_rng(zlib.crc32(text.encode("utf-8")))
    return rng.random(EMBED_DIM).astype("float32")


_fake_embeddings = types.ModuleType("app.rag.embeddings")
_fake_embeddings.create_embedding = lambda text: _vector(text)
_fake_embeddings.create_embeddings = lambda chunks: np.stack([_vector(c) for c in chunks])
sys.modules["app.rag.embeddings"] = _fake_embeddings


@pytest.fixture(autouse=True)
def clean_state(tmp_path, monkeypatch):
    """Empty database and a private working directory for every test.

    storage/ is a relative path, so changing the working directory sends all
    cached documents to a temp folder that pytest deletes afterwards.
    """
    monkeypatch.chdir(tmp_path)
    from app.db.db import database

    for table in ("chat_history", "conversations", "documents"):
        database.cursor.execute(f"DELETE FROM {table}")
    database.connection.commit()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    # raise_server_exceptions=False: an unhandled error comes back as a 500
    # response, the same way a real client would see it.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def db():
    from app.db.db import database

    return database


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace the Groq call. Records every prompt it receives."""
    calls = []

    def _ask(prompt):
        calls.append(prompt)
        return _ask.reply

    _ask.calls = calls
    _ask.reply = "Fake answer."   # tests can change this to script the model's answer
    monkeypatch.setattr("app.routes.ask_pdf.ask_llm", _ask)
    return _ask


def make_pdf(*lines, heading="Test Document"):
    """Build a small real PDF in memory and return its bytes."""
    try:
        import pymupdf
    except ImportError:  # older PyMuPDF releases only expose `fitz`
        import fitz as pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), heading, fontsize=20)
    y = 120
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 20
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def pdf_bytes():
    return make_pdf("The capital of France is Paris.", "The capital of Japan is Tokyo.")


@pytest.fixture
def conversation_with_pdf(client, pdf_bytes):
    """A conversation that already has an uploaded PDF. Returns (conversation_id, document_id)."""
    conversation_id = client.post("/conversations").json()["conversation_id"]
    response = client.post(
        f"/upload?conversation_id={conversation_id}",
        files={"file": ("france.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    return conversation_id, response.json()["document_id"]
