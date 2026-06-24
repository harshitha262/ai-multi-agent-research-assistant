"""Tests for agent endpoints: coding, debug, and the multi-agent chat orchestrator.

These run with OPENAI_API_KEY unset (see conftest.py), exercising the
offline fallback path of every agent so the full request/response plumbing
(routing, DB persistence, response shape) is verified without needing any
external API credentials or network access.
"""


def test_generate_code(client, auth_headers):
    response = client.post(
        "/api/agents/code/generate",
        json={"prompt": "Write a function that adds two numbers", "language": "python"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert "response" in body
    assert body["language"] == "python"


def test_debug_code(client, auth_headers):
    response = client.post(
        "/api/agents/code/debug",
        json={"code": "def add(a, b):\n    return a + b", "language": "python"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert "issues_found" in body
    assert "fixed_code" in body
    assert "optimization_notes" in body


def test_chat_auto_routes_to_coding(client, auth_headers):
    response = client.post(
        "/api/chat",
        json={"message": "Write a python function to reverse a string", "agent": "auto"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["agent_used"] == "coding"
    assert body["message"]["role"] == "assistant"


def test_chat_auto_routes_to_debug(client, auth_headers):
    response = client.post(
        "/api/chat",
        json={"message": "I have a bug in my code, getting a traceback error", "agent": "auto"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["agent_used"] == "debug"


def test_chat_forced_agent(client, auth_headers):
    response = client.post(
        "/api/chat",
        json={"message": "Hello there", "agent": "research"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["agent_used"] == "research"


def test_chat_creates_and_persists_session(client, auth_headers):
    response = client.post("/api/chat", json={"message": "Hello", "agent": "research"}, headers=auth_headers)
    session_id = response.json()["session_id"]

    sessions = client.get("/api/chat/sessions", headers=auth_headers)
    assert sessions.status_code == 200
    assert any(s["id"] == session_id for s in sessions.json())

    messages = client.get(f"/api/chat/sessions/{session_id}/messages", headers=auth_headers)
    assert messages.status_code == 200
    assert len(messages.json()) == 2  # user + assistant
