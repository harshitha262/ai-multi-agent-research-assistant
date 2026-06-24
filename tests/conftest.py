"""
Pytest fixtures.

Uses a temporary on-disk SQLite database and temporary upload/vectorstore
directories for every test run, so tests never touch the developer's real
ai_assistant.db / uploads / vectorstore_data, and can run fully offline
(the LLM client automatically falls back to deterministic offline mode
when OPENAI_API_KEY is unset, which is also the default test environment).
"""
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

TMP_DIR = tempfile.mkdtemp(prefix="ai_assistant_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DIR}/test.db"
os.environ["CHROMA_PERSIST_DIR"] = os.path.join(TMP_DIR, "vectorstore_data")
os.environ["UPLOAD_DIR"] = os.path.join(TMP_DIR, "uploads")
os.environ["REPORTS_DIR"] = os.path.join(TMP_DIR, "reports")
os.environ["OPENAI_API_KEY"] = ""  # force offline fallback mode for deterministic, free tests
os.environ["RATE_LIMIT_ENABLED"] = "false"  # tests fire many requests per second from one client

from fastapi.testclient import TestClient  # noqa: E402
from backend.main import app  # noqa: E402
from backend.database.db import init_db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _init_database():
    init_db()
    yield


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def auth_headers(client):
    """Registers a fresh test user and returns Authorization headers."""
    import uuid
    username = f"testuser_{uuid.uuid4().hex[:8]}"
    response = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.com",
        "password": "testpassword123",
        "full_name": "Test User",
    })
    assert response.status_code == 201, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
