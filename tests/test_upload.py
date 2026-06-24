"""Tests for /api/documents/* (upload + RAG ingestion pipeline)."""
import io


def test_upload_txt_document(client, auth_headers):
    content = (
        b"Artificial intelligence is the simulation of human intelligence in machines. "
        b"Machine learning is a subset of AI focused on learning from data. "
        b"Deep learning uses neural networks with many layers to model complex patterns."
    )
    files = {"file": ("ai_notes.txt", io.BytesIO(content), "text/plain")}
    response = client.post("/api/documents/upload", files=files, headers=auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "ai_notes.txt"
    assert body["num_chunks"] >= 1


def test_upload_unsupported_filetype_rejected(client, auth_headers):
    files = {"file": ("data.xyz", io.BytesIO(b"some content"), "application/octet-stream")}
    response = client.post("/api/documents/upload", files=files, headers=auth_headers)
    assert response.status_code == 400


def test_list_and_delete_document(client, auth_headers):
    content = b"This is a short test document about climate change and renewable energy sources."
    files = {"file": ("climate.txt", io.BytesIO(content), "text/plain")}
    upload_response = client.post("/api/documents/upload", files=files, headers=auth_headers)
    doc_id = upload_response.json()["id"]

    list_response = client.get("/api/documents", headers=auth_headers)
    assert any(d["id"] == doc_id for d in list_response.json())

    delete_response = client.delete(f"/api/documents/{doc_id}", headers=auth_headers)
    assert delete_response.status_code == 204

    list_after = client.get("/api/documents", headers=auth_headers)
    assert not any(d["id"] == doc_id for d in list_after.json())


def test_rag_chat_on_uploaded_document(client, auth_headers):
    content = (
        b"The Eiffel Tower was completed in 1889 and is located in Paris, France. "
        b"It was designed by the engineer Gustave Eiffel and stands 330 metres tall."
    )
    files = {"file": ("eiffel.txt", io.BytesIO(content), "text/plain")}
    upload_response = client.post("/api/documents/upload", files=files, headers=auth_headers)
    doc_id = upload_response.json()["id"]

    chat_response = client.post(
        "/api/chat",
        json={"message": "When was the Eiffel Tower completed?", "agent": "rag", "document_id": doc_id},
        headers=auth_headers,
    )
    assert chat_response.status_code == 200
    assert chat_response.json()["agent_used"] == "rag"
