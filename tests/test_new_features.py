"""
Tests for the five "Most Valuable Additions":
  1. Hybrid Search (BM25 + Vector) + Re-ranking
  2. Tool Use / Function Calling (calculator + web search)
  3. Planning & Task Decomposition
  4. API Key Management
  5. Rate Limiting (smoke test only -- disabled globally in conftest)
"""
import pytest

from backend.vectorstore.chroma_store import VectorStore
from backend.agents.tools import calculator_tool
from backend.agents.tool_agent import tool_agent
from backend.agents.planner_agent import planner_agent
from backend.agents.orchestrator import run_orchestrator


# ----------------------------------------------------- hybrid search ----
def test_hybrid_search_finds_lexical_and_semantic_overlap():
    store = VectorStore("test_hybrid_collection")
    store.add_chunks([
        "The mitochondria is the powerhouse of the cell.",
        "Photosynthesis converts sunlight into chemical energy in plants.",
        "Mitochondria generate ATP through oxidative phosphorylation.",
        "The French Revolution began in 1789.",
    ])

    results = store.hybrid_query("What does the mitochondria do?", top_k=2)
    assert len(results) == 2
    texts = " ".join(r["text"] for r in results).lower()
    assert "mitochondria" in texts
    assert "french revolution" not in texts
    # rerank_score should be present and sorted descending
    scores = [r["rerank_score"] for r in results]
    assert scores == sorted(scores, reverse=True)

    store.delete_collection()


def test_hybrid_search_empty_collection_returns_empty():
    store = VectorStore("test_hybrid_empty")
    assert store.hybrid_query("anything", top_k=3) == []


# --------------------------------------------------------- calculator ----
def test_calculator_tool_basic_arithmetic():
    result = calculator_tool("(45 * 3) + 12")
    assert result["ok"] is True
    assert result["result"] == 147


def test_calculator_tool_rejects_unsafe_input():
    result = calculator_tool('__import__("os").system("echo hi")')
    assert result["ok"] is False


def test_tool_agent_routes_math_to_calculator_offline():
    result = tool_agent.run(query="calculate 7 * 6")
    assert result["extra"]["tool_used"] == "calculator"
    assert "42" in result["response"]


# ----------------------------------------------------------- planner ----
def test_planner_decomposes_multi_part_query_offline():
    subtasks = planner_agent._decompose_heuristic(
        "What is the capital of France? Then tell me its population."
    )
    assert len(subtasks) >= 2


def test_planner_single_question_not_decomposed():
    subtasks = planner_agent._decompose_heuristic("What is the capital of France?")
    assert len(subtasks) == 1


def test_planner_run_with_no_documents_falls_back_gracefully():
    result = planner_agent.run(query="Compare X and Y, and then summarize Z", collection_names=[])
    assert "response" in result
    assert isinstance(result.get("sources"), list)


# ------------------------------------------------------- orchestrator ----
def test_orchestrator_routes_calculation_to_tool_agent():
    result = run_orchestrator("calculate 12 + 8")
    assert result["agent_used"] == "tool"


def test_orchestrator_routes_plain_question_to_general_agent():
    result = run_orchestrator("Tell me about renewable energy")
    assert result["agent_used"] == "general"


def test_orchestrator_routes_document_question_to_research_when_docs_present():
    result = run_orchestrator(
        "According to the document, what is renewable energy?",
        collection_names=["some_collection"],
    )
    assert result["agent_used"] == "research"


def test_orchestrator_general_question_not_misrouted_to_research_without_docs():
    # Regression test: a plain general-knowledge question must NOT be sent
    # to the Research agent when the user has no documents uploaded --
    # it should get a direct LLM answer instead of "No documents available".
    result = run_orchestrator("What is machine learning?", collection_names=[])
    assert result["agent_used"] == "general"
    assert "No documents are available" not in result["response"]


# ----------------------------------------------------------- api keys ----
def test_create_list_and_revoke_api_key(client, auth_headers):
    create_resp = client.post(
        "/api/keys", json={"name": "ci-key", "rate_limit_per_minute": 30}, headers=auth_headers
    )
    assert create_resp.status_code == 201, create_resp.text
    body = create_resp.json()
    assert body["api_key"].startswith("sk_live_")
    key_id = body["id"]
    plaintext_key = body["api_key"]

    # The plaintext key works for authentication via X-API-Key header,
    # with no Authorization header at all.
    me_resp = client.get("/api/auth/me", headers={"X-API-Key": plaintext_key})
    assert me_resp.status_code == 200, me_resp.text

    list_resp = client.get("/api/keys", headers=auth_headers)
    assert list_resp.status_code == 200
    assert any(k["id"] == key_id for k in list_resp.json())
    # plaintext key must never be echoed back in the list endpoint
    assert "api_key" not in list_resp.json()[0]

    revoke_resp = client.delete(f"/api/keys/{key_id}", headers=auth_headers)
    assert revoke_resp.status_code == 204

    # A revoked key must no longer authenticate.
    me_after_revoke = client.get("/api/auth/me", headers={"X-API-Key": plaintext_key})
    assert me_after_revoke.status_code == 401


def test_invalid_api_key_is_rejected(client):
    resp = client.get("/api/auth/me", headers={"X-API-Key": "sk_live_not_a_real_key"})
    assert resp.status_code == 401
